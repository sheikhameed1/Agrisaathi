"""Hand-worked unit tests for the Sell / Store / Wait & MSP procurement calculator."""

from datetime import date
from decimal import Decimal

from app.schemas.market import CalculatorInput
from app.services.calculator_service import calculate_sell_or_store


def test_potato_store_with_subsidy_hand_worked() -> None:
    """Q=100 q potato, P_now=800, loss=5%, rent=200/q, eligible private cold storage -> subsidy=10,000.

    sell_now = 100*800 - 0 - 100*25 - 100*30 = 80000 - 2500 - 3000 = 74500 (745/q)
    effective Q after 5% loss = 95 q
    expected P_later=1250:
      gross=95*1250=118750, load=95*25=2375, transport=95*30=2850, rent=100*200=20000, subsidy=10000
      net = 118750 - 2375 - 2850 - 20000 + 10000 = 103525 (1035.25/q)
    low P_later=1050:
      gross=95*1050=99750, net = 99750 - 2375 - 2850 - 20000 + 10000 = 84525 (845.25/q)
    """
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("100"),
        price_now_q=Decimal("800"),
        price_later_low_q=Decimal("1050"),
        price_later_expected_q=Decimal("1250"),
        price_later_high_q=Decimal("1400"),
        commission_pct=Decimal("0"),
        loading_weighing_q=Decimal("25"),
        transport_q=Decimal("30"),
        storage_rent_q=Decimal("200"),
        loss_pct=Decimal("5"),
        eligible_private_cold_storage=True,
        min_acceptable_take_home_q=Decimal("800"),
    )
    res = calculate_sell_or_store(inp, store_advantage_pct=Decimal("5"), confidence="medium")

    assert res.sell_now_net == Decimal("74500.00")
    assert res.sell_now_net_per_q == Decimal("745.00")
    assert res.subsidy_applied == Decimal("10000.00")
    assert res.store_label == "cold_storage"
    assert res.scenarios[0].net_take_home == Decimal("84525.00")  # low
    assert res.scenarios[1].net_take_home == Decimal("103525.00")  # expected
    assert res.suggested_action == "store"


def test_potato_subsidy_capped_at_20000() -> None:
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("350"),  # 350*100 = 35000 -> capped at 20000
        price_now_q=Decimal("800"),
        eligible_private_cold_storage=True,
        min_acceptable_take_home_q=Decimal("700"),
    )
    res = calculate_sell_or_store(inp, confidence="high")
    assert res.subsidy_applied == Decimal("20000.00")


def test_wheat_never_gets_potato_subsidy_and_compares_msp() -> None:
    inp = CalculatorInput(
        crop="wheat",
        quantity_q=Decimal("50"),
        price_now_q=Decimal("2400"),
        price_later_low_q=Decimal("2350"),
        price_later_expected_q=Decimal("2450"),
        price_later_high_q=Decimal("2550"),
        loading_weighing_q=Decimal("20"),
        transport_q=Decimal("30"),
        eligible_private_cold_storage=True,  # MUST be ignored for wheat
        msp_price_q=Decimal("2585"),
        procurement_open=True,
        procurement_transport_q=Decimal("35"),
        min_acceptable_take_home_q=Decimal("2300"),
    )
    res = calculate_sell_or_store(inp, confidence="high")
    assert res.subsidy_applied == Decimal("0.00")
    assert res.store_label == "home_storage"
    assert res.procurement is not None
    # 50 * (2585 - 20 - 35) = 50 * 2530 = 126500
    assert res.procurement.net_take_home == Decimal("126500.00")
    assert res.suggested_action == "procurement_msp"


def test_no_minimum_price_asks_instead_of_storing() -> None:
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("80"),
        price_now_q=Decimal("900"),
        price_later_low_q=Decimal("1200"),
        price_later_expected_q=Decimal("1300"),
        price_later_high_q=Decimal("1500"),
        min_acceptable_take_home_q=None,
    )
    res = calculate_sell_or_store(inp, confidence="high")
    assert res.suggested_action == "ask_minimum_price"


def test_missing_later_prices_never_get_invented_forecasts() -> None:
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("80"),
        price_now_q=Decimal("900"),
        min_acceptable_take_home_q=Decimal("900"),
    )
    res = calculate_sell_or_store(inp, confidence="low")
    assert res.scenarios == []
    assert res.suggested_action == "need_price_range"
    assert "storage cannot be compared" in " ".join(res.reason_lines).lower()


def test_low_confidence_never_recommends_store() -> None:
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("80"),
        price_now_q=Decimal("800"),
        price_later_low_q=Decimal("1300"),
        price_later_expected_q=Decimal("1500"),
        price_later_high_q=Decimal("1700"),
        min_acceptable_take_home_q=Decimal("900"),
    )
    res = calculate_sell_or_store(inp, confidence="low")
    assert res.suggested_action == "sell_now"


def test_cash_need_split_computes_smallest_forced_qty_and_shortfall() -> None:
    # unit net = 1000 - 25 - 25 = 950/q. Need 20000 -> ceil(20000/950) = 22 q -> net 20900
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("50"),
        price_now_q=Decimal("1000"),
        price_later_low_q=Decimal("950"),
        price_later_expected_q=Decimal("1050"),
        price_later_high_q=Decimal("1150"),
        loading_weighing_q=Decimal("25"),
        transport_q=Decimal("25"),
        cash_needed=Decimal("20000"),
        cash_by=date(2027, 1, 10),
        later_sale_date=date(2027, 4, 15),
        min_acceptable_take_home_q=Decimal("900"),
    )
    res = calculate_sell_or_store(inp, confidence="high")
    assert res.suggested_action == "split_sell_and_store"
    assert res.cash_split is not None
    assert res.cash_split.sell_now_qty_q == Decimal("22.00")
    assert res.cash_split.remaining_qty_q == Decimal("28.00")
    assert res.cash_split.net_from_forced_sale == Decimal("20900.00")
    assert res.cash_split.covers_full_need is True
