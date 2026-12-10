# UrjaSetu — System Working & Architecture Guide

UrjaSetu is a decision-support and power-dispatch system for rural electricity distribution during drought-induced supply shortages. It replaces blind fixed-rotational load shedding with a **Hybrid Mixed-Integer Linear Program (MILP)** solved via **SciPy HiGHS**.

---

## 1. End-to-End Workflow

```mermaid
flowchart LR
    CSV["villages.csv (763 Sangli Villages)"] --> IMP["simulator/import_villages_csv.py"]
    IMP --> DB[("SQLite / rural_power.db<br/>Villages, Feeders, Outage Debt")]
    DB --> API["FastAPI Backend<br/>(Port 8000)"]
    API --> SCORING["Priority & Outage-Debt Scoring<br/>(priority.py)"]
    SCORING --> MILP["Hybrid MILP Solver<br/>(scipy.optimize.milp / HiGHS)"]
    MILP -->|"Allocations & Rationale"| API
    API -->|"Record Outages & Debt"| DB
    API <--> UI["React Operator Console<br/>(Port 5173)"]
```

1. **Data Ingestion (`simulator/import_villages_csv.py`)**:
   - Imports **763 villages** across **10 talukas** in Sangli district from `villages.csv`, including `population`, `has_primary_health_center`, `has_water_treatment`, and `outage_debt_mwh`.
   - Generates **1,844 calibrated 11kV distribution feeders** (**348** critical PHC/drinking-water feeders, **396** smart-meter-limited feeders) and **1,715** historical outage records.
2. **Scoring & Priority (`backend/app/services/priority.py`)**:
   - Normalizes user weights `(w_c, w_f, w_e)` so `w_c + w_f + w_e = 1.0`.
   - Computes anti-starvation fairness `F_i` by combining `villages.outage_debt_mwh` (60%) and `outage_history` duration (40%).
   - Applies priority tiers (`1`: Critical, `2`: Domestic, `3`: Commercial, `4`: Agricultural), boosting `AGRICULTURAL_PUMP` feeders during their scheduled `[irrigation_start_hour, irrigation_end_hour]` window.
3. **Hybrid MILP Optimization (`backend/app/optimizer/`)**:
   - **Critical feeders (`is_critical = True`)**: Never throttled. Modeled with binary variable $z_i \in \{0, 1\}$ where $P_i = D_i z_i$. Hard-protected ($z_i = 1$) whenever supply allows, or ranked strictly by criticality in extreme deficits (`CRITICAL_TIER_OFFSET = 100.0`).
   - **Default non-critical feeders (`smart_meter_limiting = False`)**: Strictly binary ON/OFF ($P_i = D_i y_i,\ y_i \in \{0, 1\}$), preventing unrealistic fractional throttling on standard 11kV breakers.
   - **Smart-meter feeders (`smart_meter_limiting = True`)**: Semi-continuous ($P_i^{\min} y_i \le P_i \le D_i y_i,\ y_i \in \{0, 1\}$), allowing smooth curtailment down to $P_i^{\min}$ (default `40%` of demand) when energized.
   - **Switching & Robustness**: Respects `min_on_slots`, `min_off_slots`, `max_toggles_per_day`, and robust supply reserves $S_{\text{eff}} = \max(0, S - \Gamma \cdot \sigma_S)$.
4. **Closed-Loop Feedback & Audit (`backend/app/database/repositories.py`)**:
   - Every persisted run (`POST /api/optimization/run`) logs `allocation_results`, `feeder_allocations`, `audit_logs`, `outage_history`, updates feeder switching state (`prev_on`, `consecutive_slots_in_state`, `toggles_used_today`), and increments `villages.outage_debt_mwh` for unserved energy.
   - Manual operator overrides (`POST /api/allocations/{result_id}/override`) validate demand and substation supply caps, recalculate fairness metrics, update `outage_history` and `outage_debt_mwh`, and record an audit trail entry.

---

## 2. Core Modules

| Layer | File | Responsibility |
|---|---|---|
| **Database & Migrations** | `backend/app/database/connection.py`, `database/schema.sql` | SQLite/MySQL schema and automatic column migration |
| **Repositories** | `backend/app/database/repositories.py` | Taluka-scoped queries, run persistence, override validation, outage/debt updates |
| **Scoring & Fairness** | `backend/app/services/priority.py`, `backend/app/services/fairness.py` | Weight normalization, irrigation-window boosts, Gini & Fairness Index calculation |
| **Optimizer Core** | `backend/app/optimizer/objective.py`, `constraints.py`, `solver.py` | Single-step Hybrid MILP, Rolling-Horizon multi-period MILP, and Rotational Baseline |
| **REST API** | `backend/app/api/feeders.py`, `supply.py`, `optimization.py`, `history.py` | FastAPI endpoints for feeders, talukas, supply, optimization, overrides, and audit logs |
| **Frontend UI** | `frontend/src/pages/*.jsx`, `frontend/src/components/*.jsx` | Dispatch Overview, Feeder Registry, Solver Sandbox, and Audit & Outages ledger |

---

## 3. Key API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `GET` | `/api/talukas` | List talukas with village counts, population, and total outage debt |
| `GET` | `/api/feeders?taluka=Atpadi` | List feeders with computed priority & debt scores |
| `GET` | `/api/supply/summary?taluka=Atpadi` | Aggregated demand, available generation, deficit, and grid frequency |
| `POST` | `/api/optimization/compare` | Side-by-side dry-run comparison: Hybrid MILP vs. Fixed Rotational Baseline |
| `POST` | `/api/optimization/run` | Execute Hybrid MILP, persist allocations, update outage debt & switching state |
| `POST` | `/api/optimization/horizon` | Multi-period rolling-horizon MILP with switching transitions & robust reserve |
| `POST` | `/api/allocations/{result_id}/approve` | Approve and log a persisted dispatch schedule |
| `POST` | `/api/allocations/{result_id}/override` | Manually override a feeder's MW setpoint with supply-cap validation & audit log |
| `GET` | `/api/history/allocations`, `/audit`, `/outages` | View past runs, operator audit trail, and outage records |
