from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from ..database.repositories import SupplyRepository, FeederRepository
from ..schemas.allocation import SupplyReadingCreate, SupplySummaryResponse, ScenarioRequest

router = APIRouter(prefix="/api", tags=["supply"])

SCENARIOS = {
    "NORMAL": {
        "available_supply_mw": 26.0,
        "drought_index": 0.1,
        "grid_frequency_hz": 50.02,
        "description": "Full hydro & thermal generation available. Supply exceeds demand.",
    },
    "MODERATE_SHORTAGE": {
        "available_supply_mw": 18.5,
        "drought_index": 0.45,
        "grid_frequency_hz": 49.92,
        "description": "Mild hydro curtailment. 6.7 MW shortage requiring equitable shedding.",
    },
    "SEVERE_DROUGHT": {
        "available_supply_mw": 14.0,
        "drought_index": 0.75,
        "grid_frequency_hz": 49.80,
        "description": "El Niño drought impact on hydroelectric reservoirs. 11.2 MW deficit.",
    },
    "EXTREME_CRISIS": {
        "available_supply_mw": 8.0,
        "drought_index": 0.95,
        "grid_frequency_hz": 49.65,
        "description": "Extreme reservoir depletion. Tests critical hospital and water guarantees.",
    },
}


@router.get("/supply/summary", response_model=SupplySummaryResponse)
def get_supply_summary(taluka: Optional[str] = Query(default=None)):
    reading = SupplyRepository.get_latest()
    all_feeders = FeederRepository.get_all()
    total_grid_demand = sum(float(f["demand_mw"]) for f in all_feeders)

    scoped_feeders = FeederRepository.get_all(taluka=taluka) if taluka and taluka.upper() != "ALL" else all_feeders
    actual_demand = sum(float(f["demand_mw"]) for f in scoped_feeders)

    raw_available = float(reading.get("available_supply_mw", 15.0))
    if taluka and taluka.upper() != "ALL" and total_grid_demand > 0:
        available = raw_available * (actual_demand / total_grid_demand)
    else:
        available = raw_available
    shortage = max(0.0, actual_demand - available)

    # Classify state
    ratio = available / actual_demand if actual_demand > 0 else 1.0
    if ratio >= 1.0:
        status = "NORMAL"
    elif ratio >= 0.70:
        status = "MODERATE_SHORTAGE"
    elif ratio >= 0.45:
        status = "SEVERE_SHORTAGE"
    else:
        status = "CRITICAL_DEFICIT"

    return SupplySummaryResponse(
        available_supply_mw=round(available, 2),
        total_demand_mw=round(actual_demand, 2),
        shortage_mw=round(shortage, 2),
        drought_index=float(reading.get("drought_index", 0.0)),
        grid_frequency_hz=float(reading.get("grid_frequency_hz", 50.0)),
        timestamp=str(reading.get("timestamp", "")),
        status=status,
    )


@router.post("/readings")
def record_supply_reading(payload: SupplyReadingCreate):
    feeders = FeederRepository.get_all()
    actual_demand = sum(float(f["demand_mw"]) for f in feeders)
    demand = payload.total_demand_mw if payload.total_demand_mw is not None else actual_demand

    row = SupplyRepository.create_reading(
        available_supply_mw=payload.available_supply_mw,
        total_demand_mw=demand,
        drought_index=payload.drought_index,
        frequency_hz=payload.grid_frequency_hz,
    )
    return {"message": "Supply reading recorded successfully", "reading": row}


@router.post("/simulator/scenario")
def set_simulator_scenario(payload: ScenarioRequest):
    scenario = SCENARIOS.get(payload.scenario_type)
    if not scenario:
        raise HTTPException(status_code=400, detail="Unknown scenario type")

    feeders = FeederRepository.get_all()
    total_demand = sum(float(f["demand_mw"]) for f in feeders)

    row = SupplyRepository.create_reading(
        available_supply_mw=scenario["available_supply_mw"],
        total_demand_mw=total_demand,
        drought_index=scenario["drought_index"],
        frequency_hz=scenario["grid_frequency_hz"],
    )

    return {
        "scenario": payload.scenario_type,
        "description": scenario["description"],
        "reading": row,
    }
