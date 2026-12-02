from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import norm


def optimize_replenishment(
    current_stock: int,
    quantity_on_order: int,
    avg_daily_demand: float,
    demand_std: float,
    lead_time_days: int,
    lead_time_std_days: float,
    ordering_cost: float,
    holding_cost_per_unit_year: float,
    shortage_cost_per_unit: float,
    demand_multiplier: float = 1.0,
    lead_time_delta_days: int = 0,
    service_level_target: float = 0.95,
    holding_cost_multiplier: float = 1.0,
) -> dict[str, Any]:
    """
    Operations-research inventory optimization using SciPy continuous cost minimization,
    safety-stock demand-lead-time variance convolution, and EOQ modeling.
    """
    eff_daily_demand = max(0.5, float(avg_daily_demand) * float(demand_multiplier))
    eff_demand_std = max(0.2, float(demand_std) * float(demand_multiplier))
    eff_lead_time = max(1, int(lead_time_days) + int(lead_time_delta_days))
    eff_lt_std = max(0.3, float(lead_time_std_days))

    annual_demand = eff_daily_demand * 365.0
    eff_holding = max(0.5, float(holding_cost_per_unit_year) * float(holding_cost_multiplier))
    eff_ordering = max(5.0, float(ordering_cost))
    eff_shortage = max(2.0, float(shortage_cost_per_unit))

    # Safety stock accounting for both demand & supplier lead-time uncertainty
    z_score = float(norm.ppf(min(max(service_level_target, 0.80), 0.995)))
    sigma_lt_demand = math.sqrt(eff_lead_time * (eff_demand_std ** 2) + (eff_daily_demand ** 2) * (eff_lt_std ** 2))
    safety_stock = int(math.ceil(z_score * sigma_lt_demand))
    reorder_point = int(math.ceil(eff_daily_demand * eff_lead_time + safety_stock))

    # Classical EOQ baseline
    analytical_eoq = math.sqrt((2.0 * annual_demand * eff_ordering) / eff_holding)

    # SciPy continuous total expected annual cost minimization over order quantity Q
    # Includes ordering cost + cycle/safety holding cost + expected cycle shortage penalty
    def total_annual_cost(q: float) -> float:
        q_safe = max(1.0, q)
        order_cost = (annual_demand / q_safe) * eff_ordering
        hold_cost = ((q_safe / 2.0) + safety_stock) * eff_holding
        cycles_per_year = annual_demand / q_safe
        expected_shortage_per_cycle = sigma_lt_demand * float(norm.pdf(z_score) - z_score * (1.0 - service_level_target))
        shortage_cost = max(0.0, cycles_per_year * expected_shortage_per_cycle * eff_shortage)
        return order_cost + hold_cost + shortage_cost

    bounds_low = max(5.0, eff_daily_demand * 2.0)
    bounds_high = max(bounds_low + 50.0, analytical_eoq * 3.5)
    opt_res = minimize_scalar(total_annual_cost, bounds=(bounds_low, bounds_high), method="bounded")
    optimal_q = int(max(1, round(float(opt_res.x))))

    optimal_stock = reorder_point + optimal_q
    inventory_position = int(current_stock) + int(quantity_on_order)

    if inventory_position <= reorder_point:
        recommended_order_qty = max(optimal_q, reorder_point - inventory_position + optimal_q // 2)
    else:
        recommended_order_qty = 0

    est_holding_cost = round(((optimal_q / 2.0) + safety_stock) * eff_holding, 2)
    cycles = annual_demand / max(1.0, optimal_q)
    expected_short_units = max(0.0, cycles * sigma_lt_demand * float(norm.pdf(z_score) - z_score * (1.0 - service_level_target)))
    est_shortage_cost = round(expected_short_units * eff_shortage, 2)
    total_policy_cost = round(float(opt_res.fun), 2)

    # Compare against naive fixed-monthly reorder policy (30 days of demand, zero dynamic safety buffer)
    naive_q = max(10.0, eff_daily_demand * 30.0)
    naive_ss = max(0.0, eff_daily_demand * 2.0)
    naive_z = (naive_ss) / max(0.5, sigma_lt_demand)
    naive_sl = float(norm.cdf(naive_z))
    naive_short_per_cycle = sigma_lt_demand * float(norm.pdf(naive_z) - naive_z * (1.0 - naive_sl))
    baseline_policy_cost = round(
        (annual_demand / naive_q) * eff_ordering
        + ((naive_q / 2.0) + naive_ss) * eff_holding
        + max(0.0, (annual_demand / naive_q) * naive_short_per_cycle * eff_shortage),
        2,
    )
    potential_savings = round(max(0.0, baseline_policy_cost - total_policy_cost), 2)

    days_of_supply = current_stock / eff_daily_demand
    stockout_days_prevented = max(0, int(round(eff_lead_time - days_of_supply))) if recommended_order_qty > 0 else 0

    if current_stock <= safety_stock:
        urgency = "Critical"
        reason = (
            f"On-hand stock ({current_stock} units) is at or below safety buffer ({safety_stock} units). "
            f"Immediate order of {recommended_order_qty} units recommended to protect {service_level_target*100:.1f}% SLA."
        )
    elif inventory_position <= reorder_point:
        urgency = "High"
        reason = (
            f"Inventory position ({inventory_position} units) breached reorder point ({reorder_point} units). "
            f"Order optimal EOQ batch ({recommended_order_qty} units) across {eff_lead_time}-day supplier lead time."
        )
    elif current_stock > optimal_stock * 1.45:
        urgency = "Low"
        reason = (
            f"Stock exceeds optimal ceiling ({optimal_stock} units). Pause replenishment and redistribute excess "
            f"inventory to reduce ${est_holding_cost:,.0f}/yr carrying overhead."
        )
    else:
        urgency = "Medium"
        reason = (
            f"Stock position is healthy above ROP ({reorder_point} units). Next scheduled EOQ trigger of "
            f"{optimal_q} units projected in {max(1, int((inventory_position - reorder_point) / eff_daily_demand))} days."
        )

    # Generate cost curve across order quantities for interactive chart
    q_grid = np.linspace(max(10.0, optimal_q * 0.35), max(40.0, optimal_q * 2.2), 16)
    cost_curve = []
    for qv in q_grid:
        q_i = float(qv)
        h_c = ((q_i / 2.0) + safety_stock) * eff_holding
        o_c = (annual_demand / q_i) * eff_ordering
        s_c = max(0.0, (annual_demand / q_i) * sigma_lt_demand * float(norm.pdf(z_score) - z_score * (1.0 - service_level_target)) * eff_shortage)
        cost_curve.append(
            {
                "order_qty": round(q_i, 0),
                "holding_cost": round(h_c, 2),
                "ordering_cost": round(o_c, 2),
                "shortage_cost": round(s_c, 2),
                "total_cost": round(h_c + o_c + s_c, 2),
            }
        )

    return {
        "optimal_stock": optimal_stock,
        "reorder_point": reorder_point,
        "safety_stock": safety_stock,
        "eoq": int(round(analytical_eoq)),
        "recommended_order_qty": recommended_order_qty,
        "effective_daily_demand": round(eff_daily_demand, 2),
        "effective_lead_time_days": eff_lead_time,
        "estimated_holding_cost": est_holding_cost,
        "estimated_shortage_cost": est_shortage_cost,
        "total_policy_cost": total_policy_cost,
        "baseline_policy_cost": baseline_policy_cost,
        "potential_savings": potential_savings,
        "stockout_days_prevented": stockout_days_prevented,
        "urgency": urgency,
        "reason": reason,
        "cost_curve": cost_curve,
    }
