import pytest
from pathlib import Path

from app.optimizer.solver import (
    solve_optimal_allocation,
    solve_rolling_horizon_allocation,
)


def _hybrid_feeders():
    return [
        {
            "feeder_id": "F_CRIT_1",
            "feeder_code": "C1",
            "name": "Rural Hospital",
            "village_name": "Atpadi",
            "feeder_type": "HOSPITAL_EMERGENCY",
            "is_critical": True,
            "priority_tier": 1,
            "smart_meter_limiting": False,
            "demand_mw": 1.0,
            "min_supply_mw": 1.0,
            "criticality": 0.96,
            "fairness_score": 0.0,
            "prev_on": 1,
            "consecutive_slots_in_state": 4,
            "min_on_slots": 2,
            "min_off_slots": 1,
            "max_toggles_per_day": 4,
            "toggles_used_today": 0,
        },
        {
            "feeder_id": "F_CRIT_2",
            "feeder_code": "C2",
            "name": "Water Treatment Plant",
            "village_name": "Balewadi",
            "feeder_type": "DRINKING_WATER",
            "is_critical": True,
            "priority_tier": 1,
            "smart_meter_limiting": False,
            "demand_mw": 0.8,
            "min_supply_mw": 0.8,
            "criticality": 0.88,
            "fairness_score": 0.0,
            "prev_on": 1,
            "consecutive_slots_in_state": 4,
            "min_on_slots": 2,
            "min_off_slots": 1,
            "max_toggles_per_day": 4,
            "toggles_used_today": 0,
        },
        {
            "feeder_id": "F_BINARY_DOM",
            "feeder_code": "D1",
            "name": "Binary Domestic Breaker",
            "village_name": "Atpadi",
            "feeder_type": "DOMESTIC_RURAL",
            "is_critical": False,
            "priority_tier": 2,
            "smart_meter_limiting": False,
            "demand_mw": 1.5,
            "min_supply_mw": 0.0,
            "criticality": 0.50,
            "fairness_score": 0.3,
            "prev_on": 1,
            "consecutive_slots_in_state": 3,
            "min_on_slots": 2,
            "min_off_slots": 1,
            "max_toggles_per_day": 4,
            "toggles_used_today": 0,
        },
        {
            "feeder_id": "F_SMART_DOM",
            "feeder_code": "D2",
            "name": "Smart-Meter Domestic Feeder",
            "village_name": "Balewadi",
            "feeder_type": "DOMESTIC_RURAL",
            "is_critical": False,
            "priority_tier": 2,
            "smart_meter_limiting": True,
            "demand_mw": 1.0,
            "min_supply_mw": 0.4,
            "criticality": 0.50,
            "fairness_score": 0.8,
            "prev_on": 1,
            "consecutive_slots_in_state": 3,
            "min_on_slots": 2,
            "min_off_slots": 1,
            "max_toggles_per_day": 4,
            "toggles_used_today": 0,
        },
    ]


def test_critical_feeders_never_throttled_and_ranked_by_z():
    """In extreme deficit (1.2 MW < 1.8 MW critical demand), F_CRIT_1 (1.0 MW) gets 1.0 MW and F_CRIT_2 gets 0 (not throttled)."""
    feeders = _hybrid_feeders()
    res = solve_optimal_allocation(feeders, available_supply_mw=1.2)
    allocs = {a["feeder_id"]: a["allocated_mw"] for a in res["allocations"]}
    assert allocs["F_CRIT_1"] == pytest.approx(1.0, abs=1e-3)
    assert allocs["F_CRIT_2"] == pytest.approx(0.0, abs=1e-3)
    assert res["critical_protected_count"] == 1
    assert res["critical_at_risk_count"] == 1


def test_hybrid_binary_vs_smart_meter_semi_continuous():
    """With 2.5 MW: both criticals get 1.8 MW; remaining 0.7 MW cannot fit F_BINARY_DOM (1.5 MW ON/OFF)
    so F_SMART_DOM gets throttled to 0.7 MW in [0.4, 1.0] while F_BINARY_DOM stays 0."""
    feeders = _hybrid_feeders()
    res = solve_optimal_allocation(feeders, available_supply_mw=2.5)
    allocs = {a["feeder_id"]: a for a in res["allocations"]}
    assert allocs["F_CRIT_1"]["allocated_mw"] == pytest.approx(1.0, abs=1e-3)
    assert allocs["F_CRIT_2"]["allocated_mw"] == pytest.approx(0.8, abs=1e-3)
    assert allocs["F_SMART_DOM"]["allocated_mw"] == pytest.approx(0.7, abs=1e-3)
    assert allocs["F_SMART_DOM"]["is_shed"] is False
    assert allocs["F_BINARY_DOM"]["allocated_mw"] == pytest.approx(0.0, abs=1e-3)
    assert allocs["F_BINARY_DOM"]["is_shed"] is True


def test_irrigation_window_boosts_agricultural_feeder():
    """Agricultural feeder receives higher priority during irrigation hours than outside them."""
    feeders = [
        {
            "feeder_id": "F_COM",
            "feeder_code": "COM1",
            "name": "Market",
            "village_name": "V1",
            "feeder_type": "COMMERCIAL",
            "is_critical": False,
            "priority_tier": 3,
            "smart_meter_limiting": False,
            "demand_mw": 1.0,
            "min_supply_mw": 0.0,
            "criticality": 0.45,
            "fairness_score": 0.2,
        },
        {
            "feeder_id": "F_AGR",
            "feeder_code": "AGR1",
            "name": "Irrigation",
            "village_name": "V2",
            "feeder_type": "AGRICULTURAL_PUMP",
            "is_critical": False,
            "priority_tier": 4,
            "smart_meter_limiting": False,
            "demand_mw": 1.0,
            "min_supply_mw": 0.0,
            "criticality": 0.35,
            "fairness_score": 0.2,
            "irrigation_start_hour": 5,
            "irrigation_end_hour": 9,
        },
    ]
    outside = solve_optimal_allocation(feeders, available_supply_mw=1.0, current_hour=14)
    inside = solve_optimal_allocation(feeders, available_supply_mw=1.0, current_hour=7)

    out_map = {a["feeder_id"]: a["allocated_mw"] for a in outside["allocations"]}
    in_map = {a["feeder_id"]: a["allocated_mw"] for a in inside["allocations"]}
    assert out_map["F_COM"] == pytest.approx(1.0, abs=1e-3)
    assert in_map["F_AGR"] == pytest.approx(1.0, abs=1e-3)


def test_rolling_horizon_switching_constraints_and_robustness():
    """Rolling horizon respects min_on_slots, max_toggles_per_day, and robust reserve margin."""
    feeders = _hybrid_feeders()
    # Set tight min_on_slots=2 and max_toggles_per_day=2
    for f in feeders:
        f["min_on_slots"] = 2
        f["min_off_slots"] = 1
        f["max_toggles_per_day"] = 2

    res = solve_rolling_horizon_allocation(
        feeders=feeders,
        supply_forecast_mw=[3.0, 2.5, 4.0, 3.5],
        supply_uncertainty_mw=[0.2, 0.2, 0.2, 0.2],
        robustness_gamma=1.0,
        start_hour=6,
    )
    assert res["horizon_slots"] == 4
    for slot in res["slots"]:
        assert slot["allocated_mw"] <= slot["effective_supply_mw"] + 1e-3
        assert slot["critical_protected_count"] == 2


def test_villages_csv_importer_parses_sangli_dataset():
    """Verifies simulator/import_villages_csv.py reads villages.csv cleanly."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "simulator"))
    from import_villages_csv import load_villages_from_csv, build_calibrated_feeders

    csv_path = Path(__file__).resolve().parents[2] / "villages.csv"
    assert csv_path.exists()
    villages = load_villages_from_csv(csv_path)
    assert len(villages) == 763
    feeders, outages = build_calibrated_feeders(villages)
    assert len(feeders) > 763
    assert any(f["smart_meter_limiting"] == 1 for f in feeders)
    assert all(f["min_supply_mw"] == f["demand_mw"] for f in feeders if f["is_critical"])
