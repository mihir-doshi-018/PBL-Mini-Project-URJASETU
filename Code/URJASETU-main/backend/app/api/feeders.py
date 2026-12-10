from fastapi import APIRouter, HTTPException, Query
from typing import List, Dict, Any, Optional
from ..database.repositories import FeederRepository, VillageRepository, OutageRepository
from ..services.priority import calculate_feeder_priority

router = APIRouter(prefix="/api", tags=["feeders"])


@router.get("/feeders", response_model=List[Dict[str, Any]])
def list_feeders(taluka: Optional[str] = Query(default=None)):
    feeders = FeederRepository.get_all(taluka=taluka)
    burden_summary = OutageRepository.get_feeder_burden_summary()
    max_minutes = max([b["total_minutes"] for b in burden_summary.values()], default=1)
    max_debt = max([float(f.get("outage_debt_mwh", 0.0) or 0.0) for f in feeders], default=0.0)

    enhanced_feeders = []
    for f in feeders:
        f_dict = dict(f)
        scores = calculate_feeder_priority(f_dict, burden_summary, max_minutes, max_debt_mwh=max_debt)
        f_dict.update(scores)
        enhanced_feeders.append(f_dict)

    return enhanced_feeders


@router.get("/villages")
def list_villages(taluka: Optional[str] = Query(default=None)):
    return VillageRepository.get_all(taluka=taluka)


@router.get("/talukas")
def list_talukas():
    return VillageRepository.get_talukas()


@router.patch("/feeders/{feeder_id}/status")
def update_feeder_status(feeder_id: str, status: str):
    valid_statuses = ["ONLINE", "SHED", "PARTIAL"]
    if status.upper() not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Choose from {valid_statuses}")
    success = FeederRepository.update_status(feeder_id, status.upper())
    if not success:
        raise HTTPException(status_code=404, detail="Feeder not found")
    return {"feeder_id": feeder_id, "status": status.upper(), "message": "Status updated successfully"}
