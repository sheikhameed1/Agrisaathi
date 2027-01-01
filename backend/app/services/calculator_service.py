"""Deterministic Sell / Store / Wait & MSP Procurement Calculator.

All arithmetic uses Decimal (never floats) and follows the exact formulas in the spec:
- sell_now  = Q*P_now - commission - loading_weighing - transport
- store     = Q*(1-loss)*P_later - commission - loading_weighing - transport - Q*rent + subsidy
- subsidy   = min(100*Q, 20000) ONLY for potato in eligible private cold storage
- procurement (wheat/paddy only, when centre open) = Q*MSP - loading - transport_to_centre - other

Buyer-paid mandi fee/cess is NEVER subtracted from the farmer's proceeds.
"""

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Literal

from app.schemas.market import (
    CalculatorInput,
    CalculatorResult,
    CashNeedSplit,
    ProcurementBreakdown,
    ScenarioBreakdown,
)

MONEY_Q = Decimal("0.01")
QTY_Q = Decimal("0.01")
HUNDRED = Decimal("100")
SUBSIDY_RATE_PER_Q = Decimal("100")
SUBSIDY_MAX_CAP = Decimal("20000")


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


def _qty(value: Decimal) -> Decimal:
    return value.quantize(QTY_Q, rounding=ROUND_HALF_UP)


def compute_sell_now_net_per_q(
    price_now_q: Decimal,
    commission_pct: Decimal,
    loading_weighing_q: Decimal,
    transport_q: Decimal,
) -> Decimal:
    """Net take-home per quintal for immediate mandi sale."""
    commission_q = price_now_q * (commission_pct / HUNDRED)
    return price_now_q - commission_q - loading_weighing_q - transport_q


def calculate_sell_or_store(
    data: CalculatorInput,
    store_advantage_pct: Decimal = Decimal("5.0"),
    confidence: Literal["high", "medium", "low"] = "medium",
) -> CalculatorResult:
    """Evaluate immediate sale, storage (3 scenarios), procurement (wheat/paddy), and cash need."""
    q = data.quantity_q
    p_now = data.price_now_q
    comm_rate = data.commission_pct / HUNDRED

    # Sell-now lines
    sell_now_gross = _money(q * p_now)
    sell_now_commission = _money(sell_now_gross * comm_rate)
    sell_now_loading = _money(q * data.loading_weighing_q)
    sell_now_transport = _money(q * data.transport_q)
    sell_now_net = _money(sell_now_gross - sell_now_commission - sell_now_loading - sell_now_transport)
    sell_now_net_per_q = _money(sell_now_net / q)

    # Crop-specific storage & subsidy rules (never apply cold-store subsidy to wheat/paddy)
    is_potato = data.crop == "potato"
    store_label = "cold_storage" if is_potato else "home_storage"
    subsidy = Decimal("0.00")
    if is_potato and data.eligible_private_cold_storage:
        subsidy = _money(min(SUBSIDY_RATE_PER_Q * q, SUBSIDY_MAX_CAP))

    labels: dict[str, str] = {"price_now": data.price_now_source}
    p_low = data.price_later_low_q
    p_exp = data.price_later_expected_q
    p_high = data.price_later_high_q
    has_full_range = all(v is not None for v in (p_low, p_exp, p_high))
    if not has_full_range:
        labels["price_later"] = "missing; storage cannot be compared"
    else:
        labels["price_later"] = "farmer-entered scenario, not a forecast"

    if data.storage_rent_q > 0 or data.loss_pct > 0:
        labels["storage_costs"] = "editable estimate"
    if subsidy > 0:
        labels["subsidy"] = "UP potato cold-storage example cap (verify on official portal)"

    loss_factor = Decimal("1") - (data.loss_pct / HUNDRED)
    effective_qty = _qty(q * loss_factor)

    scenarios: list[ScenarioBreakdown] = []
    scenario_prices = (( "low", p_low), ("expected", p_exp), ("high", p_high)) if has_full_range else ()
    for label, later_price in scenario_prices:
        gross = _money(effective_qty * later_price)
        commission = _money(gross * comm_rate)
        # Loading/weighing and transport incurred on the initial stored quantity or sold quantity;
        # keep consistent with spec: subtract commission, loading_weighing, transport, Q*rent, add subsidy.
        loading = _money(effective_qty * data.loading_weighing_q)
        transport = _money(effective_qty * data.transport_q)
        rent = _money(q * data.storage_rent_q)
        net = _money(gross - commission - loading - transport - rent + subsidy)
        net_per_q = _money(net / q)
        scenarios.append(
            ScenarioBreakdown(
                label=label,
                price_later_q=_money(later_price),
                effective_qty_q=effective_qty,
                gross_revenue=gross,
                commission=commission,
                loading_weighing=loading,
                transport=transport,
                storage_rent=rent,
                subsidy=subsidy,
                net_take_home=net,
                net_per_q=net_per_q,
            )
        )

    low_sc = scenarios[0] if len(scenarios) > 0 else None
    exp_sc = scenarios[1] if len(scenarios) > 1 else None

    # Wheat / paddy government procurement at MSP (only when centre is open)
    procurement: ProcurementBreakdown | None = None
    if (not is_potato) and data.procurement_open and data.msp_price_q is not None:
        proc_gross = _money(q * data.msp_price_q)
        proc_loading = _money(q * data.loading_weighing_q)
        proc_transport_rate = (
            data.procurement_transport_q if data.procurement_transport_q is not None else data.transport_q
        )
        proc_transport = _money(q * proc_transport_rate)
        proc_other = _money(q * data.procurement_other_costs_q)
        proc_net = _money(proc_gross - proc_loading - proc_transport - proc_other)
        procurement = ProcurementBreakdown(
            msp_price_q=_money(data.msp_price_q),
            gross_revenue=proc_gross,
            loading_weighing=proc_loading,
            transport_to_centre=proc_transport,
            other_costs=proc_other,
            net_take_home=proc_net,
            net_per_q=_money(proc_net / q),
        )
        labels["procurement"] = "open MSP window (verify FAQ quality norms at centre)"

    # Cash need split: smallest quantity whose immediate net proceeds cover cash_needed
    cash_split: CashNeedSplit | None = None
    if data.cash_needed is not None and data.cash_needed > 0:
        unit_net_now = compute_sell_now_net_per_q(
            p_now, data.commission_pct, data.loading_weighing_q, data.transport_q
        )
        if procurement is not None and procurement.net_per_q > unit_net_now:
            unit_net_now = procurement.net_per_q
        if unit_net_now <= 0:
            forced_qty = q
            forced_net = Decimal("0.00")
            shortfall = _money(data.cash_needed)
        else:
            needed_qty_raw = (data.cash_needed / unit_net_now).quantize(
                Decimal("1"), rounding=ROUND_CEILING
            )
            forced_qty = min(q, max(Decimal("0"), needed_qty_raw))
            forced_net = _money(forced_qty * unit_net_now)
            shortfall = _money(max(Decimal("0"), data.cash_needed - forced_net))
        remaining = _qty(max(Decimal("0"), q - forced_qty))
        cash_split = CashNeedSplit(
            cash_needed=_money(data.cash_needed),
            cash_by=data.cash_by,
            sell_now_qty_q=_qty(forced_qty),
            remaining_qty_q=remaining,
            net_from_forced_sale=forced_net,
            shortfall=shortfall,
            covers_full_need=(shortfall == Decimal("0.00")),
        )

    # Decision rules (transparent, auditable)
    reason_lines: list[str] = []
    min_acceptable = data.min_acceptable_take_home_q
    advantage_multiplier = Decimal("1") + (store_advantage_pct / HUNDRED)
    later_after_cash_due = (
        data.cash_by is not None
        and data.later_sale_date is not None
        and data.later_sale_date > data.cash_by
    )

    suggested: Literal[
        "sell_now",
        "store",
        "procurement_msp",
        "split_sell_and_store",
        "ask_minimum_price",
        "need_price_range",
    ]
    if cash_split is not None and not later_after_cash_due and cash_split.sell_now_qty_q >= q:
        suggested = "sell_now"
        reason_lines.append(
            f"Cash need of Rs {cash_split.cash_needed} requires selling the full {q} q now."
        )
        if not cash_split.covers_full_need:
            reason_lines.append(f"Estimated shortfall: Rs {cash_split.shortfall}.")
        if not has_full_range:
            reason_lines.append("Storage cannot be compared until low, expected and high later prices are entered.")
    elif cash_split is not None and cash_split.sell_now_qty_q > 0 and cash_split.remaining_qty_q > 0:
        suggested = "split_sell_and_store"
        reason_lines.append(
            f"Sell at least {cash_split.sell_now_qty_q} q now to cover Rs {cash_split.cash_needed} cash need "
            f"(net Rs {cash_split.net_from_forced_sale})."
        )
        if not has_full_range:
            reason_lines.append(
                f"For the remaining {cash_split.remaining_qty_q} q, storage cannot be compared until low, expected and high later prices are entered."
            )
        else:
            reason_lines.append(f"Evaluate the remaining {cash_split.remaining_qty_q} q separately for storage.")
        if later_after_cash_due:
            reason_lines.append("Money arriving after the cash-needed date is excluded from covering cash need.")
    elif procurement is not None and procurement.net_take_home > sell_now_net:
        # Compare procurement vs storage if eligible and full price range is available
        if (
            has_full_range
            and low_sc is not None
            and exp_sc is not None
            and confidence != "low"
            and min_acceptable is not None
            and low_sc.net_per_q >= min_acceptable
            and exp_sc.net_take_home >= procurement.net_take_home * advantage_multiplier
        ):
            suggested = "store"
            reason_lines.append(
                f"Low scenario (Rs {low_sc.net_per_q}/q) meets your minimum Rs {min_acceptable}/q "
                f"and expected storage beats MSP procurement by at least {store_advantage_pct}%."
            )
        else:
            suggested = "procurement_msp"
            reason_lines.append(
                f"Open MSP procurement nets Rs {procurement.net_take_home} (Rs {procurement.net_per_q}/q) "
                f"vs mandi Rs {sell_now_net} (Rs {sell_now_net_per_q}/q)."
            )
            if not has_full_range:
                reason_lines.append("Storage cannot be compared until low, expected and high later prices are entered.")
    elif not has_full_range:
        suggested = "need_price_range"
        reason_lines.append(
            "Storage cannot be compared: enter low, expected and high later prices."
        )
    elif min_acceptable is None:
        suggested = "ask_minimum_price"
        reason_lines.append(
            "Enter your minimum acceptable take-home per quintal before deciding whether to store."
        )
    elif confidence == "low":
        suggested = "sell_now"
        reason_lines.append(
            "Confidence is Low (missing or stale/estimated inputs). Low confidence never recommends storing."
        )
    elif (
        low_sc is not None
        and exp_sc is not None
        and low_sc.net_per_q >= min_acceptable
        and exp_sc.net_take_home >= sell_now_net * advantage_multiplier
    ):
        suggested = "store"
        reason_lines.append(
            f"Low case (Rs {low_sc.net_per_q}/q) meets minimum Rs {min_acceptable}/q, and expected net "
            f"(Rs {exp_sc.net_take_home}) beats sell-now (Rs {sell_now_net}) by >= {store_advantage_pct}%."
        )
    else:
        suggested = "sell_now"
        if low_sc is not None and low_sc.net_per_q < min_acceptable:
            reason_lines.append(
                f"Low scenario (Rs {low_sc.net_per_q}/q) falls below your minimum Rs {min_acceptable}/q."
            )
        if exp_sc is not None and exp_sc.net_take_home < sell_now_net * advantage_multiplier:
            reason_lines.append(
                f"Expected storage net (Rs {exp_sc.net_take_home}) does not beat sell-now "
                f"(Rs {sell_now_net}) by the required {store_advantage_pct}% margin."
            )

    return CalculatorResult(
        crop=data.crop,
        quantity_q=_qty(q),
        sell_now_gross=sell_now_gross,
        sell_now_commission=sell_now_commission,
        sell_now_loading_weighing=sell_now_loading,
        sell_now_transport=sell_now_transport,
        sell_now_net=sell_now_net,
        sell_now_net_per_q=sell_now_net_per_q,
        store_label=store_label,
        subsidy_applied=subsidy,
        scenarios=scenarios,
        procurement=procurement,
        cash_split=cash_split,
        suggested_action=suggested,
        reason_lines=reason_lines,
        labels=labels,
    )
