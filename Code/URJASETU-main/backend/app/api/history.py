from fastapi import APIRouter, Query
from typing import Optional
from ..database.repositories import OutageRepository, AllocationRepository, AuditRepository

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/outages")
def get_outage_history(limit: int = Query(default=100, ge=1, le=500), feeder_id: Optional[str] = None):
    return OutageRepository.get_history(limit=limit, feeder_id=feeder_id)


@router.get("/allocations")
def get_allocation_history(limit: int = Query(default=20, ge=1, le=100)):
    return AllocationRepository.get_recent(limit=limit)


@router.get("/audit")
def get_audit_trail(limit: int = Query(default=50, ge=1, le=200)):
    return AuditRepository.get_logs(limit=limit)
