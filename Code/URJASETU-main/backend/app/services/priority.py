from typing import Dict, Any, Optional, Tuple


DEFAULT_TIER_BY_TYPE = {
    "HOSPITAL_EMERGENCY": 1,
    "DRINKING_WATER": 1,
    "DOMESTIC_RURAL": 2,
    "COMMERCIAL": 3,
    "AGRICULTURAL_PUMP": 4,
}


def normalize_weights(
    criticality_weight: float = 0.50,
    fairness_weight: float = 0.30,
    essential_weight: float = 0.20,
) -> Tuple[float, float, float]:
    """Normalizes priority weights so they sum to 1.0."""
    total = float(criticality_weight) + float(fairness_weight) + float(essential_weight)
    if total <= 0.0:
        return 0.50, 0.30, 0.20
    return (
        float(criticality_weight) / total,
        float(fairness_weight) / total,
        float(essential_weight) / total,
    )


def is_in_irrigation_window(feeder: Dict[str, Any], current_hour: Optional[int]) -> bool:
    """Returns True if an agricultural feeder is inside its scheduled irrigation window."""
    if current_hour is None:
        return False
    if feeder.get("feeder_type") != "AGRICULTURAL_PUMP":
        return False
    start_h = feeder.get("irrigation_start_hour")
    end_h = feeder.get("irrigation_end_hour")
    if start_h is None or end_h is None:
        return False
    start_h, end_h = int(start_h), int(end_h)
    if start_h <= end_h:
        return start_h <= current_hour <= end_h
    return current_hour >= start_h or current_hour <= end_h


def get_effective_tier(feeder: Dict[str, Any], current_hour: Optional[int] = None) -> int:
    """Computes effective priority tier (1=Critical .. 4=Agri), boosting agri in irrigation hours."""
    if feeder.get("is_critical"):
        return 1
    base_tier = int(
        feeder.get("priority_tier")
        or DEFAULT_TIER_BY_TYPE.get(feeder.get("feeder_type", ""), 3)
    )
    if is_in_irrigation_window(feeder, current_hour) and base_tier > 2:
        return 2
    return base_tier


def calculate_feeder_priority(
    feeder: Dict[str, Any],
    burden_summary: Dict[str, Dict[str, Any]],
    max_burden_minutes: float,
    criticality_weight: float = 0.50,
    fairness_weight: float = 0.30,
    essential_weight: float = 0.20,
    max_debt_mwh: float = 0.0,
    current_hour: Optional[int] = None,
) -> Dict[str, float]:
    """Calculates normalized criticality, cumulative debt fairness, and priority score.

    Combines outage_history duration and village outage_debt_mwh (from villages.csv)
    into the anti-starvation fairness score F_i in [0, 1], and incorporates priority
    tier adjustments (including agricultural irrigation-hour boosts).
    """
    w_c, w_f, w_e = normalize_weights(criticality_weight, fairness_weight, essential_weight)
    c_i = float(feeder.get("criticality", 0.5))

    # Boost agricultural criticality moderately during active irrigation window
    if is_in_irrigation_window(feeder, current_hour):
        c_i = min(0.85, c_i + 0.25)

    feeder_id = feeder["feeder_id"]
    burden = burden_summary.get(feeder_id, {"total_minutes": 0, "count": 0})
    total_minutes = burden.get("total_minutes", 0)

    mins_norm = min(1.0, total_minutes / max_burden_minutes) if max_burden_minutes > 0 else 0.0
    debt_mwh = float(feeder.get("outage_debt_mwh", 0.0) or 0.0)
    debt_norm = min(1.0, debt_mwh / max_debt_mwh) if max_debt_mwh > 0 else 0.0

    if max_debt_mwh > 0 and max_burden_minutes > 0:
        f_i = (0.60 * debt_norm) + (0.40 * mins_norm)
    elif max_debt_mwh > 0:
        f_i = debt_norm
    else:
        f_i = mins_norm

    demand_mw = float(feeder.get("demand_mw", 0.0))
    min_supply_mw = float(feeder.get("min_supply_mw", 0.0))
    e_i = min(1.0, min_supply_mw / demand_mw) if demand_mw > 0 else 0.0

    eff_tier = get_effective_tier(feeder, current_hour)
    tier_boost = {1: 0.10, 2: 0.05, 3: 0.02, 4: 0.0}.get(eff_tier, 0.0)

    score = min(1.0, (w_c * c_i) + (w_f * f_i) + (w_e * e_i) + tier_boost)

    return {
        "criticality_score": round(c_i, 4),
        "fairness_score": round(f_i, 4),
        "essential_score": round(e_i, 4),
        "priority_score": round(score, 4),
        "effective_tier": eff_tier,
        "historical_minutes": total_minutes,
        "historical_count": burden.get("count", 0),
    }
