from typing import List, Dict, Tuple, Any, Optional
import numpy as np


def validate_optimization_inputs(
    feeders: List[Dict[str, Any]],
    available_supply_mw: float,
) -> None:
    """Validates supply and per-feeder demand/minimum-supply bounds."""
    if available_supply_mw < 0:
        raise ValueError(f"available_supply_mw must be >= 0, got {available_supply_mw}.")

    for f in feeders:
        fid = f.get("feeder_id", "<unknown>")
        d_i = float(f.get("demand_mw", 0.0))
        min_i = float(f.get("min_supply_mw", 0.0))
        if d_i < 0:
            raise ValueError(f"Feeder {fid} has negative demand_mw ({d_i}).")
        if min_i < 0:
            raise ValueError(f"Feeder {fid} has negative min_supply_mw ({min_i}).")
        if min_i > d_i + 1e-9:
            raise ValueError(
                f"Feeder {fid} has min_supply_mw ({min_i}) greater than demand_mw ({d_i})."
            )


def get_feeder_operating_mode(feeder: Dict[str, Any]) -> Tuple[bool, float]:
    """Determines whether feeder is continuously throttleable within [P_min, D] when ON.

    Rules:
      - Critical feeders: NEVER throttled -> (is_binary_only=True, min_power=demand_mw)
      - Non-critical with smart_meter_limiting=True:
          semi-continuous [P_min, D] where P_min = min_supply_mw if > 0 else 0.40 * D
      - Non-critical with smart_meter_limiting=False (default):
          if min_supply_mw > 0: semi-continuous [min_supply_mw, D]
          else: strict binary ON/OFF -> (is_binary_only=True, min_power=demand_mw)
    """
    d_i = float(feeder.get("demand_mw", 0.0))
    min_i = float(feeder.get("min_supply_mw", 0.0))
    is_crit = bool(feeder.get("is_critical", False))
    smart_meter = bool(feeder.get("smart_meter_limiting", False))

    if is_crit:
        return True, d_i

    if smart_meter:
        p_min = min_i if min_i > 0 else round(0.40 * d_i, 4)
        return False, min(d_i, p_min)

    if min_i > 0:
        return False, min(d_i, min_i)

    return True, d_i


def resolve_switching_locks(
    feeders: List[Dict[str, Any]],
    effective_supply_mw: float,
    enforce_switching: bool = True,
) -> Tuple[List[Optional[int]], List[str]]:
    """Computes safe binary locks (0, 1, or None) from switching rules without causing infeasibility.

    - min_off_slots: if prev_on==0 and consecutive < min_off -> lock y_i = 0
    - min_on_slots:  if prev_on==1 and consecutive < min_on  -> prefer lock y_i = 1 (if supply permits)
    - max_toggles_per_day: if toggles_used >= max_toggles    -> lock y_i = prev_on (if supply permits)
    """
    n = len(feeders)
    locks: List[Optional[int]] = [None] * n
    warnings: List[str] = []
    if not enforce_switching:
        return locks, warnings

    for i, f in enumerate(feeders):
        prev_on = int(f.get("prev_on", 1))
        consec = int(f.get("consecutive_slots_in_state", 99))
        min_on = int(f.get("min_on_slots", 1))
        min_off = int(f.get("min_off_slots", 1))
        toggles_used = int(f.get("toggles_used_today", 0))
        max_toggles = int(f.get("max_toggles_per_day", 99))

        if prev_on == 0 and consec < min_off:
            locks[i] = 0
        elif prev_on == 1 and consec < min_on:
            locks[i] = 1
        elif toggles_used >= max_toggles:
            locks[i] = prev_on

    # Verify ON locks don't exceed effective supply (critical ON locks take precedence)
    locked_on_min = sum(
        get_feeder_operating_mode(feeders[i])[1]
        for i in range(n)
        if locks[i] == 1
    )
    if locked_on_min > effective_supply_mw + 1e-6:
        # Relax non-critical ON locks first so grid balance remains feasible
        for i in range(n):
            if locks[i] == 1 and not feeders[i].get("is_critical"):
                locks[i] = None
        locked_on_min = sum(
            get_feeder_operating_mode(feeders[i])[1]
            for i in range(n)
            if locks[i] == 1
        )
        if locked_on_min > effective_supply_mw + 1e-6:
            locks = [0 if lk == 0 else None for lk in locks]
        warnings.append(
            "Switching ON-lock constraints relaxed on non-critical feeders due to supply deficit."
        )

    return locks, warnings


def build_bounds_and_constraints(
    feeders: List[Dict[str, Any]],
    available_supply_mw: float,
    strict_critical_protection: bool = True,
) -> Tuple[List[Tuple[float, float]], Any, Any, List[str]]:
    """Legacy LP bounds builder preserved for compatibility."""
    validate_optimization_inputs(feeders, available_supply_mw)

    n = len(feeders)
    if n == 0:
        return [], None, None, ["No feeders provided for optimization."]

    bounds = []
    warnings = []

    total_min_essential = sum(
        float(f.get("min_supply_mw", 0.0)) for f in feeders if f.get("is_critical")
    )
    critical_feasible = available_supply_mw >= total_min_essential

    if strict_critical_protection and not critical_feasible:
        warnings.append(
            f"CRITICAL DEFICIT: Available supply ({available_supply_mw:.2f} MW) is less than the minimum essential "
            f"demand ({total_min_essential:.2f} MW). Critical minimum guarantees relaxed to avoid complete grid collapse."
        )

    for f in feeders:
        d_i = float(f.get("demand_mw", 0.0))
        min_i = float(f.get("min_supply_mw", 0.0)) if f.get("is_critical") else 0.0
        lb = min_i if (strict_critical_protection and critical_feasible and min_i > 0) else 0.0
        bounds.append((lb, d_i))

    return bounds, [np.ones(n)], [available_supply_mw], warnings
