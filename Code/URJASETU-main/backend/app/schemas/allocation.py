from typing import List, Optional
from pydantic import BaseModel, Field, model_validator


class SupplyReadingCreate(BaseModel):
    available_supply_mw: float = Field(ge=0.0, description="Available power generation in MW")
    total_demand_mw: Optional[float] = Field(default=None, description="Optional override of total demand")
    drought_index: float = Field(default=0.0, ge=0.0, le=1.0)
    grid_frequency_hz: float = Field(default=50.0, ge=45.0, le=55.0)


class SupplySummaryResponse(BaseModel):
    available_supply_mw: float
    total_demand_mw: float
    shortage_mw: float
    drought_index: float
    grid_frequency_hz: float
    timestamp: str
    status: str  # NORMAL, MODERATE_SHORTAGE, SEVERE_SHORTAGE, CRITICAL_DEFICIT


class FeederAllocationItem(BaseModel):
    feeder_id: str
    feeder_code: str
    feeder_name: str
    village_name: str
    feeder_type: str
    is_critical: bool
    requested_mw: float
    allocated_mw: float
    curtailed_mw: float
    min_supply_mw: float
    is_shed: bool
    priority_score: float
    fairness_penalty: float
    decision_reason: str


class OptimizationRequest(BaseModel):
    available_supply_mw: Optional[float] = Field(default=None, ge=0.0)
    criticality_weight: float = Field(default=0.50, ge=0.0, le=1.0)
    fairness_weight: float = Field(default=0.30, ge=0.0, le=1.0)
    essential_demand_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    strict_critical_protection: bool = True
    algorithm: str = Field(default="SCIPY_HIGHS_MILP", description="SCIPY_HIGHS_MILP or ROTATIONAL_BASELINE")
    interval_minutes: int = Field(default=60, ge=1, le=1440, description="Duration of interval in minutes")
    taluka: Optional[str] = Field(default=None, description="Optional taluka filter (e.g., Atpadi, Jat)")
    current_hour: Optional[int] = Field(default=None, ge=0, le=23, description="Hour of day (0-23) for irrigation window boost")
    supply_uncertainty_mw: float = Field(default=0.0, ge=0.0, description="Forecast uncertainty margin in MW")
    robustness_gamma: float = Field(default=0.0, ge=0.0, le=3.0, description="Robust reserve multiplier")
    enforce_switching: bool = True

    @model_validator(mode="after")
    def check_positive_weights(self):
        if (self.criticality_weight + self.fairness_weight + self.essential_demand_weight) <= 0.0:
            raise ValueError("At least one priority weight must be greater than 0.")
        return self


class HorizonOptimizationRequest(BaseModel):
    supply_forecast_mw: List[float] = Field(..., min_length=1, max_length=48)
    supply_uncertainty_mw: Optional[List[float]] = None
    robustness_gamma: float = Field(default=1.0, ge=0.0, le=3.0)
    start_hour: int = Field(default=6, ge=0, le=23)
    switching_penalty: float = Field(default=0.08, ge=0.0)
    criticality_weight: float = Field(default=0.50, ge=0.0, le=1.0)
    fairness_weight: float = Field(default=0.30, ge=0.0, le=1.0)
    essential_demand_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    strict_critical_protection: bool = True
    taluka: Optional[str] = None


class OptimizationResultResponse(BaseModel):
    result_id: str
    timestamp: str
    available_supply_mw: float
    total_demand_mw: float
    shortage_mw: float
    unserved_mw: float
    fairness_index: float
    critical_protected_count: int
    critical_at_risk_count: int
    approval_status: str
    algorithm_used: str
    operator_notes: Optional[str] = ""
    allocations: List[FeederAllocationItem]
    infeasible_warning: Optional[str] = None


class ApprovalRequest(BaseModel):
    operator_name: str = Field(default="Grid Operator")
    notes: Optional[str] = ""


class OverrideRequest(BaseModel):
    operator_name: str = Field(default="Chief Dispatcher")
    feeder_id: str
    override_mw: float = Field(ge=0.0)
    reason: str = Field(..., min_length=3)


class ScenarioRequest(BaseModel):
    scenario_type: str = Field(..., pattern="^(NORMAL|MODERATE_SHORTAGE|SEVERE_DROUGHT|EXTREME_CRISIS)$")
