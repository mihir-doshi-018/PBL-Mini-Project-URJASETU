import math
import uuid
import time
from typing import List, Dict, Any, Optional
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix

from .objective import build_objective_weights, build_milp_objective
from .constraints import (
    validate_optimization_inputs,
    get_feeder_operating_mode,
    resolve_switching_locks,
)
from ..services.fairness import evaluate_fairness_metrics


def compute_is_shed(allocated_mw: float, requested_mw: float, min_supply_mw: float) -> bool:
    """Determines whether a feeder is effectively shed based on minimum viable supply or served fraction."""
    if requested_mw <= 0:
        return False
    if min_supply_mw > 0:
        return allocated_mw < (min_supply_mw - 1e-6)
    return (allocated_mw / requested_mw) < 0.01


def _enforce_supply_cap_after_rounding(
    raw_powers: List[float],
    demands: List[float],
    lower_bounds: List[float],
    weights: List[float],
    available_supply_mw: float,
) -> List[float]:
    """Rounds allocations to 3 decimals and trims excess so sum(P) <= available_supply_mw."""
    rounded = [max(0.0, min(demands[i], round(raw_powers[i], 3))) for i in range(len(raw_powers))]
    if sum(rounded) <= available_supply_mw + 1e-9:
        return rounded

    order = sorted(range(len(rounded)), key=lambda idx: (weights[idx], idx))
    for floor_limit_mode in ("lower_bound", "zero"):
        excess = sum(rounded) - available_supply_mw
        if excess <= 1e-9:
            break
        for idx in order:
            if excess <= 1e-9:
                break
            floor_val = lower_bounds[idx] if floor_limit_mode == "lower_bound" else 0.0
            reducible = rounded[idx] - floor_val
            if reducible <= 0:
                continue
            cut = min(reducible, excess)
            new_val = math.floor(max(0.0, rounded[idx] - cut) * 1000.0 + 1e-9) / 1000.0
            actual_cut = rounded[idx] - new_val
            rounded[idx] = round(new_val, 3)
            excess -= actual_cut

    return rounded


def _empty_result(available_supply_mw: float, algorithm_used: str, start_time: float) -> Dict[str, Any]:
    return {
        "result_id": f"{'ROT' if 'ROTATIONAL' in algorithm_used else 'OPT'}_{uuid.uuid4().hex[:8].upper()}",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "available_supply_mw": round(available_supply_mw, 2),
        "effective_supply_mw": round(available_supply_mw, 2),
        "total_demand_mw": 0.0,
        "shortage_mw": 0.0,
        "unserved_mw": 0.0,
        "total_allocated_mw": 0.0,
        "fairness_index": 1.0,
        "gini_inequity": 0.0,
        "burden_std_dev": 0.0,
        "village_breakdown": [],
        "critical_protected_count": 0,
        "critical_at_risk_count": 0,
        "approval_status": "BASELINE_BENCHMARK" if "ROTATIONAL" in algorithm_used else "PENDING",
        "algorithm_used": algorithm_used,
        "solve_time_ms": round((time.time() - start_time) * 1000, 2),
        "allocations": [],
        "infeasible_warning": "No feeders provided for optimization.",
    }


def solve_optimal_allocation(
    feeders: List[Dict[str, Any]],
    available_supply_mw: float,
    criticality_weight: float = 0.50,
    fairness_weight: float = 0.30,
    essential_weight: float = 0.20,
    strict_critical_protection: bool = True,
    current_hour: Optional[int] = None,
    supply_uncertainty_mw: float = 0.0,
    robustness_gamma: float = 0.0,
    enforce_switching: bool = True,
) -> Dict[str, Any]:
    """Solves Hybrid MILP via SciPy HiGHS (`scipy.optimize.milp`).

    Control model:
      - Critical feeders (is_critical=True): never throttled -> P_i = D_i * z_i, z_i in {0, 1}.
        When supply permits, z_i = 1 is enforced; in deficit, ranked by z_i criticality.
      - Non-critical smart-meter feeders (smart_meter_limiting=True): semi-continuous
        P_min * y_i <= P_i <= D_i * y_i, y_i in {0, 1}.
      - Non-critical default feeders: binary ON/OFF (P_i = D_i * y_i, or [P_min, D_i] if min_supply_mw > 0).
      - Switching continuity: respects min_on_slots, min_off_slots, max_toggles_per_day,
        and penalizes unnecessary state transitions.
      - Robustness: effective supply S_eff = max(0, S - Gamma * sigma_S).
    """
    start_time = time.time()
    validate_optimization_inputs(feeders, available_supply_mw)

    if not feeders:
        return _empty_result(available_supply_mw, "SCIPY_HIGHS_MILP", start_time)

    n = len(feeders)
    demands = [float(f["demand_mw"]) for f in feeders]
    total_demand = sum(demands)
    effective_supply = max(0.0, float(available_supply_mw) - max(0.0, float(robustness_gamma)) * max(0.0, float(supply_uncertainty_mw)))
    shortage_mw = max(0.0, total_demand - effective_supply)

    warnings: List[str] = []
    if robustness_gamma > 0 and supply_uncertainty_mw > 0:
        warnings.append(
            f"Robust reserve applied: {effective_supply:.2f} MW usable out of {available_supply_mw:.2f} MW "
            f"(margin {robustness_gamma * supply_uncertainty_mw:.2f} MW)."
        )

    # Critical feasibility check (critical feeders are never throttled: need full demand D_i)
    total_critical_demand = sum(demands[i] for i, f in enumerate(feeders) if f.get("is_critical"))
    critical_feasible = effective_supply >= total_critical_demand - 1e-6

    if strict_critical_protection and not critical_feasible:
        warnings.append(
            f"CRITICAL DEFICIT: Effective supply ({effective_supply:.2f} MW) is below full critical feeder demand "
            f"({total_critical_demand:.2f} MW). Critical feeders ranked by binary satisfaction z_i."
        )

    # Switching locks
    sw_locks, sw_warnings = resolve_switching_locks(feeders, effective_supply, enforce_switching=enforce_switching)
    warnings.extend(sw_warnings)

    # Objective coefficients
    power_w, binary_w = build_milp_objective(
        feeders,
        criticality_weight=criticality_weight,
        fairness_weight=fairness_weight,
        essential_weight=essential_weight,
        current_hour=current_hour,
    )
    c = -np.array(power_w + binary_w, dtype=float)
    integrality = np.concatenate([np.zeros(n), np.ones(n)])

    # Variable bounds: x = [P_0..P_{n-1}, y_0..y_{n-1}]
    lb_vars = np.zeros(2 * n, dtype=float)
    ub_vars = np.zeros(2 * n, dtype=float)
    for i, f in enumerate(feeders):
        ub_vars[i] = demands[i]
        y_lb, y_ub = 0.0, 1.0

        if sw_locks[i] is not None:
            y_lb = float(sw_locks[i])
            y_ub = float(sw_locks[i])

        if f.get("is_critical") and strict_critical_protection and critical_feasible:
            y_lb = 1.0
            y_ub = 1.0

        lb_vars[n + i] = y_lb
        ub_vars[n + i] = y_ub

    # Sparse linear constraint matrix:
    # For each feeder i:
    #   If binary_only (critical or default ON/OFF): P_i - D_i * y_i == 0  (1 row)
    #   Else (semi-continuous):
    #     P_i - D_i * y_i <= 0
    #     P_i - P_min_i * y_i >= 0  (2 rows)
    # Plus 1 global supply row: sum(P_i) <= effective_supply
    row_specs = []
    for i, f in enumerate(feeders):
        is_binary_only, p_min = get_feeder_operating_mode(f)
        if is_binary_only or demands[i] <= 0:
            row_specs.append(("eq", i, demands[i]))
        else:
            row_specs.append(("ub", i, demands[i]))
            row_specs.append(("lb", i, p_min))

    num_rows = len(row_specs) + 1
    A = lil_matrix((num_rows, 2 * n), dtype=float)
    c_lb = np.full(num_rows, -np.inf, dtype=float)
    c_ub = np.full(num_rows, np.inf, dtype=float)

    for r_idx, (kind, i, coeff) in enumerate(row_specs):
        A[r_idx, i] = 1.0
        A[r_idx, n + i] = -coeff
        if kind == "eq":
            c_lb[r_idx] = 0.0
            c_ub[r_idx] = 0.0
        elif kind == "ub":
            c_ub[r_idx] = 0.0
        elif kind == "lb":
            c_lb[r_idx] = 0.0

    # Global supply constraint in last row
    A[num_rows - 1, :n] = 1.0
    c_ub[num_rows - 1] = effective_supply

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb_vars, ub_vars),
        constraints=LinearConstraint(A.tocsc(), c_lb, c_ub),
        options={"time_limit": 5.0},
    )

    if not res.success:
        # Retry once without switching locks if locks over-constrained the problem
        if enforce_switching and any(lk is not None for lk in sw_locks):
            lb_vars[n:] = [1.0 if (f.get("is_critical") and strict_critical_protection and critical_feasible) else 0.0 for f in feeders]
            ub_vars[n:] = 1.0
            res = milp(
                c=c,
                integrality=integrality,
                bounds=Bounds(lb_vars, ub_vars),
                constraints=LinearConstraint(A.tocsc(), c_lb, c_ub),
                options={"time_limit": 5.0},
            )
            if res.success:
                warnings.append("Switching locks relaxed to maintain grid feasibility.")

    if not res.success:
        warnings.append(f"MILP solver status: {res.message}. Applied priority greedy fallback.")
        raw_powers = [0.0] * n
        y_vals = [0] * n
        rem = effective_supply
        for idx in sorted(range(n), key=lambda k: -(binary_w[k] + power_w[k])):
            if rem >= demands[idx] - 1e-6:
                raw_powers[idx] = demands[idx]
                y_vals[idx] = 1
                rem -= demands[idx]
            elif not get_feeder_operating_mode(feeders[idx])[0]:
                _, p_min = get_feeder_operating_mode(feeders[idx])
                if rem >= p_min - 1e-6:
                    raw_powers[idx] = min(demands[idx], rem)
                    y_vals[idx] = 1
                    rem = 0.0
    else:
        raw_powers = [max(0.0, float(val)) for val in res.x[:n]]
        y_vals = [int(round(val)) for val in res.x[n:]]

    scalar_weights = build_objective_weights(
        feeders,
        criticality_weight=criticality_weight,
        fairness_weight=fairness_weight,
        essential_weight=essential_weight,
        current_hour=current_hour,
    )
    lower_bounds = [
        (get_feeder_operating_mode(f)[1] if y_vals[i] == 1 else 0.0)
        for i, f in enumerate(feeders)
    ]
    allocated_powers = _enforce_supply_cap_after_rounding(
        raw_powers, demands, lower_bounds, scalar_weights, effective_supply
    )

    allocations = []
    critical_protected = 0
    critical_at_risk = 0

    for i, f in enumerate(feeders):
        req = demands[i]
        alloc = allocated_powers[i]
        curtailed = round(max(0.0, req - alloc), 3)
        min_sup = float(f.get("min_supply_mw", 0.0))
        is_crit = bool(f.get("is_critical", False))
        smart_meter = bool(f.get("smart_meter_limiting", False))
        p_score = float(f.get("priority_score", 0.5))
        f_score = float(f.get("fairness_score", 0.0))

        # Critical feeders are never throttled: protected iff full demand served (or >= min_sup)
        eff_min = req if is_crit else min_sup
        is_shed = (y_vals[i] == 0) or compute_is_shed(alloc, req, eff_min)

        if is_crit:
            if not is_shed and alloc >= req - 1e-3:
                critical_protected += 1
                reason = f"Protected (ON): Critical {f['feeder_type']} served at full demand ({req:.2f} MW)."
            else:
                critical_at_risk += 1
                reason = f"CRITICAL SHED: Severe deficit prevented serving {f['feeder_type']} ({req:.2f} MW)."
        elif is_shed:
            if sw_locks[i] == 0:
                reason = "Held OFF by minimum-off switching constraint."
            elif f_score < 0.35:
                reason = f"Breaker OFF: Shed with lower outage debt (debt score {f_score:.2f})."
            else:
                reason = "Breaker OFF due to substation capacity deficit."
        elif curtailed > 1e-3:
            mode_lbl = "Smart-meter throttled" if smart_meter else "Semi-continuous curtailed"
            reason = f"{mode_lbl} ({alloc:.2f}/{req:.2f} MW) to balance village equity."
        else:
            reason = f"Energized (ON) at full {req:.2f} MW (Priority: {p_score:.2f})."

        allocations.append({
            "feeder_id": f["feeder_id"],
            "feeder_code": f["feeder_code"],
            "feeder_name": f["name"],
            "village_name": f.get("village_name", ""),
            "feeder_type": f["feeder_type"],
            "is_critical": is_crit,
            "smart_meter_limiting": smart_meter,
            "is_on": not is_shed,
            "requested_mw": req,
            "allocated_mw": alloc,
            "curtailed_mw": curtailed,
            "min_supply_mw": min_sup,
            "is_shed": is_shed,
            "priority_score": p_score,
            "fairness_penalty": round(f_score, 4),
            "decision_reason": reason,
        })

    fairness_metrics = evaluate_fairness_metrics(allocations)
    total_allocated = sum(a["allocated_mw"] for a in allocations)
    unserved_mw = max(0.0, total_demand - total_allocated)
    elapsed_ms = round((time.time() - start_time) * 1000, 2)

    return {
        "result_id": f"OPT_{uuid.uuid4().hex[:8].upper()}",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "available_supply_mw": round(available_supply_mw, 2),
        "effective_supply_mw": round(effective_supply, 2),
        "total_demand_mw": round(total_demand, 2),
        "shortage_mw": round(shortage_mw, 2),
        "unserved_mw": round(unserved_mw, 2),
        "total_allocated_mw": round(total_allocated, 2),
        "fairness_index": fairness_metrics["fairness_index"],
        "gini_inequity": fairness_metrics["gini_inequity"],
        "burden_std_dev": fairness_metrics["burden_std_dev"],
        "village_breakdown": fairness_metrics["village_breakdown"],
        "critical_protected_count": critical_protected,
        "critical_at_risk_count": critical_at_risk,
        "approval_status": "PENDING",
        "algorithm_used": "SCIPY_HIGHS_MILP",
        "solve_time_ms": elapsed_ms,
        "allocations": allocations,
        "infeasible_warning": " | ".join(warnings) if warnings else None,
    }


def solve_rolling_horizon_allocation(
    feeders: List[Dict[str, Any]],
    supply_forecast_mw: List[float],
    supply_uncertainty_mw: Optional[List[float]] = None,
    robustness_gamma: float = 1.0,
    start_hour: int = 6,
    switching_penalty: float = 0.08,
    criticality_weight: float = 0.50,
    fairness_weight: float = 0.30,
    essential_weight: float = 0.20,
    strict_critical_protection: bool = True,
) -> Dict[str, Any]:
    """Multi-period rolling-horizon Hybrid MILP with min ON/OFF, max daily toggles, and robust supply.

    Variables per (feeder i, slot t in 0..H-1):
      - P_{i,t} in [0, D_i]
      - y_{i,t} in {0, 1}
      - u_{i,t}, v_{i,t} in {0, 1} (turn-on / turn-off indicators)
    """
    start_time = time.time()
    H = len(supply_forecast_mw)
    if H == 0:
        raise ValueError("supply_forecast_mw must contain at least 1 horizon slot.")
    for s in supply_forecast_mw:
        validate_optimization_inputs(feeders, s)

    if not feeders:
        return {"horizon_slots": H, "slots": [], "solve_time_ms": 0.0, "algorithm_used": "SCIPY_HIGHS_ROLLING_MILP"}

    n = len(feeders)
    uncertainties = supply_uncertainty_mw if supply_uncertainty_mw is not None else [0.0] * H
    if len(uncertainties) != H:
        raise ValueError("supply_uncertainty_mw length must match supply_forecast_mw.")

    eff_supplies = [
        max(0.0, float(supply_forecast_mw[t]) - max(0.0, robustness_gamma) * max(0.0, float(uncertainties[t])))
        for t in range(H)
    ]

    # Layout: for each t in 0..H-1, block of 4*n variables: [P_{:,t}, y_{:,t}, u_{:,t}, v_{:,t}]
    block = 4 * n
    total_vars = H * block

    c = np.zeros(total_vars, dtype=float)
    integrality = np.zeros(total_vars, dtype=float)
    lb_vars = np.zeros(total_vars, dtype=float)
    ub_vars = np.ones(total_vars, dtype=float)

    demands = [float(f["demand_mw"]) for f in feeders]
    total_crit_demand = sum(demands[i] for i, f in enumerate(feeders) if f.get("is_critical"))

    for t in range(H):
        hour_t = (start_hour + t) % 24
        power_w, binary_w = build_milp_objective(
            feeders,
            criticality_weight=criticality_weight,
            fairness_weight=fairness_weight,
            essential_weight=essential_weight,
            current_hour=hour_t,
            switching_penalty=0.0,  # handled explicitly via u_{i,t}, v_{i,t}
        )
        base = t * block
        crit_feasible_t = eff_supplies[t] >= total_crit_demand - 1e-6

        for i, f in enumerate(feeders):
            # P_{i,t}
            c[base + i] = -power_w[i]
            ub_vars[base + i] = demands[i]

            # y_{i,t}
            c[base + n + i] = -binary_w[i]
            integrality[base + n + i] = 1
            if f.get("is_critical") and strict_critical_protection and crit_feasible_t:
                lb_vars[base + n + i] = 1.0

            # u_{i,t}, v_{i,t} (switching indicators)
            c[base + 2 * n + i] = switching_penalty
            c[base + 3 * n + i] = switching_penalty
            integrality[base + 2 * n + i] = 1
            integrality[base + 3 * n + i] = 1

    # Count constraints cleanly using dynamic list of (cols, vals, lb, ub)
    rows: List[Tuple[List[int], List[float], float, float]] = []

    for t in range(H):
        base = t * block
        # 1. Supply balance at slot t
        rows.append(([base + i for i in range(n)], [1.0] * n, -np.inf, eff_supplies[t]))

        for i, f in enumerate(feeders):
            is_binary_only, p_min = get_feeder_operating_mode(f)
            p_idx = base + i
            y_idx = base + n + i
            u_idx = base + 2 * n + i
            v_idx = base + 3 * n + i

            # 2. Semi-continuous / binary coupling
            if is_binary_only or demands[i] <= 0:
                rows.append(([p_idx, y_idx], [1.0, -demands[i]], 0.0, 0.0))
            else:
                rows.append(([p_idx, y_idx], [1.0, -demands[i]], -np.inf, 0.0))
                rows.append(([p_idx, y_idx], [1.0, -p_min], 0.0, np.inf))

            # 3. Switching transition: y_{i,t} - y_{i,t-1} - u_{i,t} + v_{i,t} = 0
            if t == 0:
                prev_y = float(int(f.get("prev_on", 1)))
                rows.append(([y_idx, u_idx, v_idx], [1.0, -1.0, 1.0], prev_y, prev_y))
            else:
                prev_y_idx = (t - 1) * block + n + i
                rows.append(([y_idx, prev_y_idx, u_idx, v_idx], [1.0, -1.0, -1.0, 1.0], 0.0, 0.0))

            # u_{i,t} + v_{i,t} <= 1
            rows.append(([u_idx, v_idx], [1.0, 1.0], -np.inf, 1.0))

            # 4. Min ON duration: sum_{tau=max(0, t-L_on+1)..t} u_{i,tau} - y_{i,t} <= 0
            l_on = max(1, min(H, int(f.get("min_on_slots", 2))))
            tau_start = max(0, t - l_on + 1)
            u_cols = [tau * block + 2 * n + i for tau in range(tau_start, t + 1)]
            if y_idx not in u_cols:
                rows.append((u_cols + [y_idx], [1.0] * len(u_cols) + [-1.0], -np.inf, 0.0))

            # 5. Min OFF duration: sum_{tau=max(0, t-L_off+1)..t} v_{i,tau} + y_{i,t} <= 1
            l_off = max(1, min(H, int(f.get("min_off_slots", 1))))
            tau_start_off = max(0, t - l_off + 1)
            v_cols = [tau * block + 3 * n + i for tau in range(tau_start_off, t + 1)]
            rows.append((v_cols + [y_idx], [1.0] * len(v_cols) + [1.0], -np.inf, 1.0))

    # 6. Max toggles per horizon/day per feeder
    for i, f in enumerate(feeders):
        max_tog = max(0, int(f.get("max_toggles_per_day", 4)) - int(f.get("toggles_used_today", 0)))
        tog_cols = []
        for t in range(H):
            tog_cols.extend([t * block + 2 * n + i, t * block + 3 * n + i])
        rows.append((tog_cols, [1.0] * len(tog_cols), -np.inf, float(max_tog)))

    A = lil_matrix((len(rows), total_vars), dtype=float)
    c_lb = np.empty(len(rows), dtype=float)
    c_ub = np.empty(len(rows), dtype=float)
    for r_idx, (cols, vals, lo, hi) in enumerate(rows):
        A[r_idx, cols] = vals
        c_lb[r_idx] = lo
        c_ub[r_idx] = hi

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb_vars, ub_vars),
        constraints=LinearConstraint(A.tocsc(), c_lb, c_ub),
        options={"time_limit": 10.0},
    )

    if not res.success:
        raise RuntimeError(f"Rolling-horizon MILP infeasible or failed: {res.message}")

    slots = []
    total_switches = 0
    for t in range(H):
        base = t * block
        p_t = [round(max(0.0, float(res.x[base + i])), 3) for i in range(n)]
        y_t = [int(round(res.x[base + n + i])) for i in range(n)]
        u_t = [int(round(res.x[base + 2 * n + i])) for i in range(n)]
        v_t = [int(round(res.x[base + 3 * n + i])) for i in range(n)]
        total_switches += sum(u_t) + sum(v_t)

        slot_allocs = []
        crit_prot = 0
        crit_risk = 0
        for i, f in enumerate(feeders):
            req = demands[i]
            alloc = min(req, p_t[i])
            curtailed = round(max(0.0, req - alloc), 3)
            is_shed = y_t[i] == 0
            if f.get("is_critical"):
                if not is_shed and alloc >= req - 1e-3:
                    crit_prot += 1
                else:
                    crit_risk += 1
            slot_allocs.append({
                "feeder_id": f["feeder_id"],
                "village_name": f.get("village_name", ""),
                "is_critical": bool(f.get("is_critical", False)),
                "requested_mw": req,
                "allocated_mw": alloc,
                "curtailed_mw": curtailed,
                "is_shed": is_shed,
                "switched_on": bool(u_t[i]),
                "switched_off": bool(v_t[i]),
            })

        fm = evaluate_fairness_metrics(slot_allocs)
        slots.append({
            "slot_index": t,
            "hour": (start_hour + t) % 24,
            "forecast_supply_mw": round(supply_forecast_mw[t], 2),
            "effective_supply_mw": round(eff_supplies[t], 2),
            "allocated_mw": round(sum(a["allocated_mw"] for a in slot_allocs), 2),
            "unserved_mw": round(sum(a["curtailed_mw"] for a in slot_allocs), 2),
            "fairness_index": fm["fairness_index"],
            "critical_protected_count": crit_prot,
            "critical_at_risk_count": crit_risk,
            "allocations": slot_allocs,
        })

    return {
        "result_id": f"HRZ_{uuid.uuid4().hex[:8].upper()}",
        "algorithm_used": "SCIPY_HIGHS_ROLLING_MILP",
        "horizon_slots": H,
        "total_switches": total_switches,
        "solve_time_ms": round((time.time() - start_time) * 1000, 2),
        "slots": slots,
    }


def solve_rotational_baseline(
    feeders: List[Dict[str, Any]],
    available_supply_mw: float,
) -> Dict[str, Any]:
    """Simulates standard Fixed Rotational Load Shedding for comparison."""
    start_time = time.time()
    validate_optimization_inputs(feeders, available_supply_mw)

    if not feeders:
        return _empty_result(available_supply_mw, "ROTATIONAL_FIXED_BASELINE", start_time)

    total_demand = sum(float(f["demand_mw"]) for f in feeders)
    shortage_mw = max(0.0, total_demand - available_supply_mw)

    current_supply = available_supply_mw
    allocations = []
    critical_protected = 0
    critical_at_risk = 0

    for f in feeders:
        req = float(f["demand_mw"])
        is_crit = bool(f.get("is_critical", False))
        min_sup = float(f.get("min_supply_mw", 0.0))

        if current_supply >= req:
            alloc = round(req, 3)
            current_supply = max(0.0, current_supply - alloc)
            curtailed = round(max(0.0, req - alloc), 3)
            is_shed = compute_is_shed(alloc, req, req if is_crit else min_sup)
            reason = "Supplied under standard rotation order."
            if is_crit:
                critical_protected += 1
        elif current_supply > 0.0:
            alloc = math.floor(min(req, current_supply) * 1000.0 + 1e-9) / 1000.0
            current_supply = 0.0
            curtailed = round(max(0.0, req - alloc), 3)
            is_shed = compute_is_shed(alloc, req, req if is_crit else min_sup)
            reason = "Curtailed at cutoff boundary of rotational group."
            if is_crit:
                if alloc >= req - 1e-3:
                    critical_protected += 1
                else:
                    critical_at_risk += 1
        else:
            alloc = 0.0
            curtailed = req
            is_shed = True
            reason = "Shed by fixed rotational schedule (blind to hospital/water criticality)."
            if is_crit:
                critical_at_risk += 1

        allocations.append({
            "feeder_id": f["feeder_id"],
            "feeder_code": f["feeder_code"],
            "feeder_name": f["name"],
            "village_name": f.get("village_name", ""),
            "feeder_type": f["feeder_type"],
            "is_critical": is_crit,
            "requested_mw": req,
            "allocated_mw": alloc,
            "curtailed_mw": curtailed,
            "min_supply_mw": min_sup,
            "is_shed": is_shed,
            "priority_score": 0.0,
            "fairness_penalty": 0.0,
            "decision_reason": reason,
        })

    fairness_metrics = evaluate_fairness_metrics(allocations)
    total_allocated = sum(a["allocated_mw"] for a in allocations)
    unserved_mw = max(0.0, total_demand - total_allocated)
    elapsed_ms = round((time.time() - start_time) * 1000, 2)

    return {
        "result_id": f"ROT_{uuid.uuid4().hex[:8].upper()}",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "available_supply_mw": round(available_supply_mw, 2),
        "total_demand_mw": round(total_demand, 2),
        "shortage_mw": round(shortage_mw, 2),
        "unserved_mw": round(unserved_mw, 2),
        "total_allocated_mw": round(total_allocated, 2),
        "fairness_index": fairness_metrics["fairness_index"],
        "gini_inequity": fairness_metrics["gini_inequity"],
        "burden_std_dev": fairness_metrics["burden_std_dev"],
        "village_breakdown": fairness_metrics["village_breakdown"],
        "critical_protected_count": critical_protected,
        "critical_at_risk_count": critical_at_risk,
        "approval_status": "BASELINE_BENCHMARK",
        "algorithm_used": "ROTATIONAL_FIXED_BASELINE",
        "solve_time_ms": elapsed_ms,
        "allocations": allocations,
        "infeasible_warning": "Fixed rotational baseline does not respect essential infrastructure priority." if critical_at_risk > 0 else None,
    }
