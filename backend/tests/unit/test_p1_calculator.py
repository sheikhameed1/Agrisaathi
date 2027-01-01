"""Tests for P1.2 (missing price range does not hide cash-need split or open MSP) and 1.1 (chat calculator)."""

from decimal import Decimal

from app.schemas.market import CalculatorInput
from app.services.calculator_service import calculate_sell_or_store


def test_p1_2_missing_price_range_keeps_cash_split_and_uses_need_price_range() -> None:
    # Missing later prices + cash need -> must still return cash_split and split_sell_and_store (not ask_minimum_price)
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("100"),
        price_now_q=Decimal("1000"),
        cash_needed=Decimal("25000"),
        min_acceptable_take_home_q=Decimal("1100"),
    )
    res = calculate_sell_or_store(inp)
    assert res.cash_split is not None
    assert res.suggested_action == "split_sell_and_store"
    assert any("storage" in line.lower() or "later" in line.lower() for line in res.reason_lines)


def test_p1_2_missing_price_range_keeps_open_msp() -> None:
    # Missing later prices + open MSP higher than mandi -> must recommend procurement_msp
    inp = CalculatorInput(
        crop="wheat",
        quantity_q=Decimal("50"),
        price_now_q=Decimal("2100"),
        msp_price_q=Decimal("2425"),
        procurement_open=True,
    )
    res = calculate_sell_or_store(inp)
    assert res.procurement is not None
    assert res.suggested_action == "procurement_msp"


def test_p1_2_missing_price_range_without_cash_or_msp_returns_need_price_range() -> None:
    inp = CalculatorInput(
        crop="potato",
        quantity_q=Decimal("50"),
        price_now_q=Decimal("1000"),
    )
    res = calculate_sell_or_store(inp)
    assert res.suggested_action == "need_price_range"
