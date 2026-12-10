from fastapi import APIRouter, HTTPException
from typing import Optional
from ..database.repositories import (
    FeederRepository,
    SupplyRepository,
    OutageRepository,
    AllocationRepository,
)
from ..schemas.allocation import (
    OptimizationRequest,
    HorizonOptimizationRequest,
    ApprovalRequest,
    OverrideRequest,
)
from ..services.priority import calculate_feeder_priority
from ..optimizer.solver import (
    solve_optimal_allocation,
    solve_rolling_horizon_allocation,
    solve_rotational_baseline,
)

router = APIRouter(prefix="/api", tags=["optimization"])


def get_prepared_feeders(
    criticality_w: float,
    fairness_w: float,
    essential_w: float,
    taluka: Optional[str] = None,
    current_hour: Optional[int] = None,
):
    feeders = FeederRepository.get_all(taluka=taluka)
    burden_summary = OutageRepository.get_feeder_burden_summary()
    max_minutes = max([b["total_minutes"] for b in burden_summary.values()], default=1)
    max_debt = max([float(f.get("outage_debt_mwh", 0.0) or 0.0) for f in feeders], default=0.0)

    prepared = []
    for f in feeders:
        f_dict = dict(f)
        scores = calculate_feeder_priority(
            f_dict,
            burden_summary,
            max_minutes,
            criticality_weight=criticality_w,
            fairness_weight=fairness_w,
            essential_weight=essential_w,
            max_debt_mwh=max_debt,
            current_hour=current_hour,
        )
        f_dict.update(scores)
        prepared.append(f_dict)
    return prepared


def _resolve_supply_mw(requested_supply: Optional[float], taluka: Optional[str]) -> float:
    if requested_supply is not None:
        return requested_supply
    reading = SupplyRepository.get_latest()
    raw_available = float(reading["available_supply_mw"])
    if taluka and taluka.upper() != "ALL":
        all_feeders = FeederRepository.get_all()
        scoped = FeederRepository.get_all(taluka=taluka)
        total_dem = sum(float(f["demand_mw"]) for f in all_feeders)
        scoped_dem = sum(float(f["demand_mw"]) for f in scoped)
        if total_dem > 0:
            return round(raw_available * (scoped_dem / total_dem), 2)
    return raw_available


@router.post("/optimization/run")
def run_optimization(payload: OptimizationRequest):
    supply_mw = _resolve_supply_mw(payload.available_supply_mw, payload.taluka)

    feeders = get_prepared_feeders(
        payload.criticality_weight,
        payload.fairness_weight,
        payload.essential_demand_weight,
        taluka=payload.taluka,
        current_hour=payload.current_hour,
    )

    try:
        if payload.algorithm == "ROTATIONAL_BASELINE":
            result = solve_rotational_baseline(feeders, supply_mw)
        else:
            result = solve_optimal_allocation(
                feeders,
                supply_mw,
                criticality_weight=payload.criticality_weight,
                fairness_weight=payload.fairness_weight,
                essential_weight=payload.essential_demand_weight,
                strict_critical_protection=payload.strict_critical_protection,
                current_hour=payload.current_hour,
                supply_uncertainty_mw=payload.supply_uncertainty_mw,
                robustness_gamma=payload.robustness_gamma,
                enforce_switching=payload.enforce_switching,
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Persist run, outage debt/history, and switching states
    AllocationRepository.save_run(
        result_id=result["result_id"],
        available_supply_mw=result["available_supply_mw"],
        total_demand_mw=result["total_demand_mw"],
        shortage_mw=result["shortage_mw"],
        unserved_mw=result["unserved_mw"],
        fairness_index=result["fairness_index"],
        critical_protected_count=result["critical_protected_count"],
        critical_at_risk_count=result["critical_at_risk_count"],
        algorithm_used=result["algorithm_used"],
        feeder_allocations=result["allocations"],
        operator_notes=result.get("infeasible_warning") or "",
    )
    OutageRepository.record_outages_for_run(
        result_id=result["result_id"],
        feeder_allocations=result["allocations"],
        interval_minutes=payload.interval_minutes,
    )
    FeederRepository.update_switching_states(result["allocations"])

    return result


@router.post("/optimization/compare")
def compare_optimization_with_baseline(payload: OptimizationRequest):
    """Executes both the Hybrid MILP Optimizer and the Fixed Rotational Baseline."""
    supply_mw = _resolve_supply_mw(payload.available_supply_mw, payload.taluka)

    feeders = get_prepared_feeders(
        payload.criticality_weight,
        payload.fairness_weight,
        payload.essential_demand_weight,
        taluka=payload.taluka,
        current_hour=payload.current_hour,
    )

    try:
        optimized = solve_optimal_allocation(
            feeders,
            supply_mw,
            criticality_weight=payload.criticality_weight,
            fairness_weight=payload.fairness_weight,
            essential_weight=payload.essential_demand_weight,
            strict_critical_protection=payload.strict_critical_protection,
            current_hour=payload.current_hour,
            supply_uncertainty_mw=payload.supply_uncertainty_mw,
            robustness_gamma=payload.robustness_gamma,
            enforce_switching=payload.enforce_switching,
        )
        baseline = solve_rotational_baseline(feeders, supply_mw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    critical_improvement = optimized["critical_protected_count"] - baseline["critical_protected_count"]
    fairness_improvement = round(optimized["fairness_index"] - baseline["fairness_index"], 4)
    gini_reduction = round(baseline["gini_inequity"] - optimized["gini_inequity"], 4)

    return {
        "supply_mw": supply_mw,
        "total_demand_mw": optimized["total_demand_mw"],
        "shortage_mw": optimized["shortage_mw"],
        "optimized": optimized,
        "baseline": baseline,
        "comparison_summary": {
            "critical_facilities_saved": max(0, critical_improvement),
            "fairness_index_boost": fairness_improvement,
            "inequity_gini_reduction": gini_reduction,
            "optimized_time_ms": optimized["solve_time_ms"],
            "conclusion": (
                f"Hybrid MILP protected {optimized['critical_protected_count']}/{optimized['critical_protected_count'] + optimized['critical_at_risk_count']} "
                f"critical facilities (vs {baseline['critical_protected_count']} in baseline) while lowering regional Gini inequity."
            ),
        },
    }


@router.post("/optimization/horizon")
def run_rolling_horizon_optimization(payload: HorizonOptimizationRequest):
    """Solves multi-period rolling-horizon Hybrid MILP with switching constraints & robust reserves."""
    feeders = get_prepared_feeders(
        payload.criticality_weight,
        payload.fairness_weight,
        payload.essential_demand_weight,
        taluka=payload.taluka,
        current_hour=payload.start_hour,
    )
    try:
        return solve_rolling_horizon_allocation(
            feeders=feeders,
            supply_forecast_mw=payload.supply_forecast_mw,
            supply_uncertainty_mw=payload.supply_uncertainty_mw,
            robustness_gamma=payload.robustness_gamma,
            start_hour=payload.start_hour,
            switching_penalty=payload.switching_penalty,
            criticality_weight=payload.criticality_weight,
            fairness_weight=payload.fairness_weight,
            essential_weight=payload.essential_demand_weight,
            strict_critical_protection=payload.strict_critical_protection,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/optimization/{result_id}")
def get_optimization_result(result_id: str):
    res = AllocationRepository.get_by_id(result_id)
    if not res:
        raise HTTPException(status_code=404, detail="Optimization result not found")
    return res


@router.post("/allocations/{result_id}/approve")
def approve_allocation(result_id: str, payload: ApprovalRequest):
    success = AllocationRepository.update_status(
        result_id=result_id,
        status="APPROVED",
        operator_name=payload.operator_name,
        notes=payload.notes or "Schedule approved for execution.",
    )
    if not success:
        raise HTTPException(status_code=404, detail="Allocation not found")
    return {"result_id": result_id, "status": "APPROVED", "operator": payload.operator_name}


@router.post("/allocations/{result_id}/override")
def override_allocation(result_id: str, payload: OverrideRequest):
    status, data = AllocationRepository.override_feeder_allocation(
        result_id=result_id,
        feeder_id=payload.feeder_id,
        override_mw=payload.override_mw,
        operator_name=payload.operator_name,
        reason=payload.reason,
    )
    if status in ("NOT_FOUND", "FEEDER_NOT_FOUND"):
        raise HTTPException(status_code=404, detail=data)
    if status in ("EXCEEDS_DEMAND", "EXCEEDS_SUPPLY"):
        raise HTTPException(status_code=400, detail=data)
    return {
        "result_id": result_id,
        "status": "OVERRIDDEN",
        "override": payload.model_dump(),
        "result": data,
    }
