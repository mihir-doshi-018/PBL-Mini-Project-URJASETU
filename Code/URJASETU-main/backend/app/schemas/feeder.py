from typing import Optional
from pydantic import BaseModel, Field


class VillageResponse(BaseModel):
    village_id: str
    name: str
    district: str
    population: int
    has_primary_health_center: bool
    has_water_treatment: bool


class FeederResponse(BaseModel):
    feeder_id: str
    feeder_code: str
    village_id: str
    name: str
    feeder_type: str
    demand_mw: float
    criticality: float = Field(ge=0.0, le=1.0)
    min_supply_mw: float
    status: str
    is_critical: bool
    village_name: str
    district: str
    population: int
    has_primary_health_center: bool
    has_water_treatment: bool
    total_outage_minutes: int
    total_outage_count: int


class FeederStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(ONLINE|SHED|PARTIAL)$")
