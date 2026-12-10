from typing import List, Dict, Any, Optional, Tuple
from ..services.priority import normalize_weights, get_effective_tier, is_in_irrigation_window

# Strict hierarchical separation: critical feeders (tier 1) always outrank non-critical
CRITICAL_TIER_OFFSET = 100.0
TIER_BONUS = {1: 0.40, 2: 0.25, 3: 0.12, 4: 0.0}


def build_objective_weights(
    feeders: List[Dict[str, Any]],
    criticality_weight: float = 0.50,
    fairness_weight: float = 0.30,
    essential_weight: float = 0.20,
    current_hour: Optional[int] = None,
) -> List[float]:
    """Builds scalar priority weights w_i per feeder without double-counting fairness."""
    w_c, w_f, w_e = normalize_weights(criticality_weight, fairness_weight, essential_weight)
    weights: List[float] = []
    for f in feeders:
        c_i = float(f.get("criticality", 0.5))
        if is_in_irrigation_window(f, current_hour):
            c_i = min(0.85, c_i + 0.25)

        if "fairness_score" in f:
            f_i = float(f.get("fairness_score", 0.0))
            d_i = float(f.get("demand_mw", 0.0))
            min_i = float(f.get("min_supply_mw", 0.0))
            e_i = min(1.0, min_i / d_i) if d_i > 0 else 0.0
            base_score = (w_c * c_i) + (w_f * f_i) + (w_e * e_i)
        else:
            base_score = float(f.get("priority_score", c_i))

        eff_tier = get_effective_tier(f, current_hour)
        tier_bonus = TIER_BONUS.get(eff_tier, 0.0)

        if bool(f.get("is_critical", False)):
            weight = CRITICAL_TIER_OFFSET + c_i + base_score
        else:
            weight = base_score + tier_bonus
        weights.append(weight)
    return weights


def build_milp_objective(
    feeders: List[Dict[str, Any]],
    criticality_weight: float = 0.50,
    fairness_weight: float = 0.30,
    essential_weight: float = 0.20,
    current_hour: Optional[int] = None,
    switching_penalty: float = 0.05,
) -> Tuple[List[float], List[float]]:
    """Builds separate objective coefficients for continuous P_i and binary y_i.

    Returns (power_weights, binary_weights) for maximization:
      - Critical feeders (P_i = D_i * z_i): high binary satisfaction weight
        CRITICAL_TIER_OFFSET * (1 + c_i) on z_i so critical facilities are ranked
        strictly by criticality regardless of MW size, plus small power_weight.
      - Non-critical feeders: energy weight on P_i + switching cost linearization
        on y_i: minimizing gamma * |y_i - prev_on_i| adds (+gamma) to y_i if
        prev_on=1 and (-gamma) if prev_on=0.
    """
    scalar_weights = build_objective_weights(
        feeders,
        criticality_weight=criticality_weight,
        fairness_weight=fairness_weight,
        essential_weight=essential_weight,
        current_hour=current_hour,
    )
    power_weights: List[float] = []
    binary_weights: List[float] = []

    for i, f in enumerate(feeders):
        is_crit = bool(f.get("is_critical", False))
        c_i = float(f.get("criticality", 0.5))
        prev_on = int(f.get("prev_on", 1))
        sw_adj = switching_penalty if prev_on == 1 else -switching_penalty

        if is_crit:
            # Binary z_i ranks critical satisfaction; tiny power term favors serving full capacity
            binary_weights.append(CRITICAL_TIER_OFFSET * (1.0 + c_i) + sw_adj)
            power_weights.append(1.0 + c_i)
        else:
            # Non-critical: reward MW delivered + switching stability on y_i
            power_weights.append(scalar_weights[i])
            binary_weights.append(0.05 * scalar_weights[i] + sw_adj)

    return power_weights, binary_weights
