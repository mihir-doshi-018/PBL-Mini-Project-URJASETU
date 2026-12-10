import pytest

from app.optimizer.solver import (
    compute_is_shed,
    solve_optimal_allocation,
    solve_rotational_baseline,
)


def _sample_feeders():
    return [
        {
            "feeder_id": "FDR_CRIT",
            "feeder_code": "HOSP-1",
            "name": "District Hospital",
            "village_name": "Kalyanpur",
            "feeder_type": "HOSPITAL_EMERGENCY",
            "is_critical": True,
            "demand_mw": 2.0,
            "min_supply_mw": 1.2,
            "criticality": 0.95,
            "fairness_score": 0.0,
            "historical_minutes": 0,
        },
        {
            "feeder_id": "FDR_AGRI",
            "feeder_code": "AGRI-1",
            "name": "Irrigation Pumps",
            "village_name": "Devgarh",
            "feeder_type": "AGRICULTURAL_PUMP",
            "is_critical": False,
            "demand_mw": 2.0,
            "min_supply_mw": 0.0,
            "criticality": 0.30,
            "fairness_score": 1.0,
            "historical_minutes": 600,
        },
    ]


def test_no_weight_inversion_under_critical_deficit():
    """Even when fairness_score=1.0 on agri and fairness_weight=0.7, hospital wins."""
    feeders = _sample_feeders()
    res = solve_optimal_allocation(
        feeders,
        available_supply_mw=2.0,
        criticality_weight=0.2,
        fairness_weight=0.7,
        essential_weight=0.1,
        strict_critical_protection=False,
    )
    alloc_map = {a["feeder_id"]: a for a in res["allocations"]}
    assert alloc_map["FDR_CRIT"]["allocated_mw"] == pytest.approx(2.0, abs=1e-3)
    assert alloc_map["FDR_AGRI"]["allocated_mw"] == pytest.approx(0.0, abs=1e-3)


def test_is_shed_uses_served_fraction_and_minimum():
    assert compute_is_shed(0.04, requested_mw=0.04, min_supply_mw=0.0) is False
    assert compute_is_shed(0.0, requested_mw=0.04, min_supply_mw=0.0) is True
    assert compute_is_shed(0.5, requested_mw=1.4, min_supply_mw=0.9) is True
    assert compute_is_shed(0.9, requested_mw=1.4, min_supply_mw=0.9) is False
    assert compute_is_shed(0.0, requested_mw=0.0, min_supply_mw=0.0) is False


def test_zero_supply():
    feeders = _sample_feeders()
    res = solve_optimal_allocation(feeders, available_supply_mw=0.0)
    assert sum(a["allocated_mw"] for a in res["allocations"]) == 0.0
    assert res["critical_at_risk_count"] == 1
    assert all(a["is_shed"] for a in res["allocations"])


def test_negative_supply_raises_value_error():
    feeders = _sample_feeders()
    with pytest.raises(ValueError):
        solve_optimal_allocation(feeders, available_supply_mw=-1.0)
    with pytest.raises(ValueError):
        solve_rotational_baseline(feeders, available_supply_mw=-1.0)


def test_empty_feeders_list():
    res = solve_optimal_allocation([], available_supply_mw=10.0)
    assert res["allocations"] == []
    assert res["fairness_index"] == 1.0
    assert res["infeasible_warning"] is not None

    rot = solve_rotational_baseline([], available_supply_mw=10.0)
    assert rot["allocations"] == []


def test_demand_less_than_min_supply_raises():
    feeders = [
        {
            "feeder_id": "FDR_BAD",
            "feeder_code": "BAD-1",
            "name": "Invalid Feeder",
            "feeder_type": "HOSPITAL_EMERGENCY",
            "is_critical": True,
            "demand_mw": 0.5,
            "min_supply_mw": 0.8,
            "criticality": 0.9,
        }
    ]
    with pytest.raises(ValueError, match="min_supply_mw"):
        solve_optimal_allocation(feeders, available_supply_mw=5.0)


def test_rounding_never_exceeds_available_supply():
    # Smart-meter semi-continuous feeders split fractional supply without exceeding S after rounding
    feeders = [
        {
            "feeder_id": f"FDR_{i}",
            "feeder_code": f"S-{i}",
            "name": f"Smart {i}",
            "village_name": f"V{i}",
            "feeder_type": "DOMESTIC_RURAL",
            "is_critical": False,
            "smart_meter_limiting": True,
            "demand_mw": 1.0,
            "min_supply_mw": 0.3336,
            "criticality": 0.5,
            "fairness_score": 0.0,
        }
        for i in range(3)
    ]
    supply = 1.0008
    res = solve_optimal_allocation(feeders, available_supply_mw=supply)
    total_allocated = sum(a["allocated_mw"] for a in res["allocations"])
    assert total_allocated <= supply + 1e-9


def test_direct_weights_respected():
    """Direct callers passing fairness_weight=0.9 should favor historical outage fairness among non-criticals."""
    feeders = [
        {
            "feeder_id": "F_HIGH_CRIT_NO_OUTAGE",
            "feeder_code": "F1",
            "name": "Commercial",
            "village_name": "V1",
            "feeder_type": "COMMERCIAL",
            "is_critical": False,
            "demand_mw": 1.0,
            "min_supply_mw": 0.0,
            "criticality": 0.8,
            "fairness_score": 0.0,
        },
        {
            "feeder_id": "F_LOW_CRIT_HIGH_OUTAGE",
            "feeder_code": "F2",
            "name": "Domestic",
            "village_name": "V2",
            "feeder_type": "DOMESTIC_RURAL",
            "is_critical": False,
            "demand_mw": 1.0,
            "min_supply_mw": 0.0,
            "criticality": 0.4,
            "fairness_score": 1.0,
        },
    ]
    res = solve_optimal_allocation(
        feeders,
        available_supply_mw=1.0,
        criticality_weight=0.1,
        fairness_weight=0.9,
        essential_weight=0.0,
    )
    alloc_map = {a["feeder_id"]: a["allocated_mw"] for a in res["allocations"]}
    assert alloc_map["F_LOW_CRIT_HIGH_OUTAGE"] == pytest.approx(1.0, abs=1e-3)
    assert alloc_map["F_HIGH_CRIT_NO_OUTAGE"] == pytest.approx(0.0, abs=1e-3)
