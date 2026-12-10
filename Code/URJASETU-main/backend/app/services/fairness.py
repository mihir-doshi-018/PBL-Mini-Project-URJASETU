import numpy as np
from typing import List, Dict, Any


def calculate_gini_coefficient(values: List[float]) -> float:
    """Calculates the Gini coefficient of an array of burden or unserved values.

    0.0 represents perfect equality, 1.0 represents total inequality.
    """
    arr = np.array(values, dtype=float)
    if len(arr) == 0:
        return 0.0
    arr = np.sort(arr)
    n = len(arr)
    sum_val = np.sum(arr)
    if sum_val == 0:
        return 0.0
    index = np.arange(1, n + 1)
    return float((2.0 * np.sum(index * arr) - (n + 1) * sum_val) / (n * sum_val))


def evaluate_fairness_metrics(feeder_allocations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluates fairness metrics across villages and feeders after an allocation run."""
    village_burdens: Dict[str, float] = {}
    village_demands: Dict[str, float] = {}
    village_supplied: Dict[str, float] = {}

    for fa in feeder_allocations:
        v_name = fa.get("village_name", "Unknown")
        curtailed = fa.get("curtailed_mw", 0.0)
        requested = fa.get("requested_mw", 0.0)
        allocated = fa.get("allocated_mw", 0.0)

        village_burdens[v_name] = village_burdens.get(v_name, 0.0) + curtailed
        village_demands[v_name] = village_demands.get(v_name, 0.0) + requested
        village_supplied[v_name] = village_supplied.get(v_name, 0.0) + allocated

    # Normalized burden per village: fraction of curtailed power
    village_curtailment_fractions = []
    village_details = []

    for v_name, curtailed in village_burdens.items():
        dem = village_demands.get(v_name, 1.0)
        fraction = curtailed / dem if dem > 0 else 0.0
        village_curtailment_fractions.append(fraction)
        village_details.append({
            "village_name": v_name,
            "demand_mw": round(dem, 2),
            "allocated_mw": round(village_supplied.get(v_name, 0.0), 2),
            "curtailed_mw": round(curtailed, 2),
            "service_ratio": round(1.0 - fraction, 4),
        })

    gini = calculate_gini_coefficient(village_curtailment_fractions)
    std_dev = float(np.std(village_curtailment_fractions)) if village_curtailment_fractions else 0.0

    return {
        "fairness_index": round(1.0 - gini, 4),  # 1.0 is most fair (0 gini)
        "gini_inequity": round(gini, 4),
        "burden_std_dev": round(std_dev, 4),
        "village_breakdown": sorted(village_details, key=lambda x: x["service_ratio"]),
    }
