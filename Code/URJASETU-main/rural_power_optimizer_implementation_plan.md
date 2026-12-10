# Smart Rural Load Shedding Optimization System

## 1. Project Overview

**Project title:** AI-Based Fair Power Allocation and Intelligent Load Shedding for Rural Electricity Distribution

Rural electricity distribution frequently faces supply shortages, particularly during El Niño-driven droughts that reduce hydroelectric power availability. When demand exceeds supply, feeders are often disconnected using manual or fixed rotational schedules. These methods may interrupt critical services and repeatedly burden the same villages.

This project proposes an optimization-based decision-support system that allocates limited electricity across rural feeders fairly and efficiently. It prioritizes essential services, accounts for historical outages, and generates explainable recommendations for operators.

### Key features

- **Real-time power allocation:** Compare available supply with feeder demand and calculate the shortage.
- **Critical-service protection:** Prioritize hospitals, drinking-water pumps, emergency facilities, and other essential services.
- **Fairness across villages:** Consider historical outage duration and frequency to avoid repeatedly shedding the same villages.
- **Decision-support dashboard:** Display feeder status, available supply, recommended schedules, fairness indicators, and decision explanations.
- **Auditability:** Store recommendations, approvals, overrides, and actual outage outcomes.

## 2. Project Objectives

1. Optimize electricity distribution during supply shortages.
2. Protect essential services through explicit priority and minimum-supply constraints.
3. Improve equity by considering historical outage duration and frequency.
4. Recalculate recommendations when supply, demand, or feeder conditions change.
5. Provide transparent explanations for recommended actions.
6. Compare optimized allocation against a fixed rotational load-shedding baseline.

## 3. System Architecture

The system follows a modular architecture with a React frontend, FastAPI backend, optimization engine, database, and feeder-data integration layer.

```mermaid
flowchart TD
    A["Feeder Data Sources<br/>Smart Meters / SCADA / CSV Simulator"]
    B["Weather and Supply Data<br/>Available MW / Drought Indicators"]
    C["Historical Outage Records"]

    A --> D
    B --> D
    C --> E

    subgraph BACKEND["Backend - Python FastAPI"]
        D["Data Ingestion and Validation"]
        E["Database and History Service"]
        F["Demand and Supply Analysis"]
        G["Optimization Engine"]
        H["Constraint and Safety Validator"]
        I["Recommendation and Audit Service"]

        D --> F
        E --> G
        F --> G
        G --> H
        H --> I
    end

    subgraph OPT["Optimization Logic"]
        J["Criticality Priority"]
        K["Outage Fairness"]
        L["Power Shortage Constraints"]
        J --> G
        K --> G
        L --> G
    end

    subgraph DATA["Database - MySQL"]
        M[("Feeders and Villages")]
        N[("Demand and Supply Readings")]
        O[("Outage History")]
        P[("Optimization Results and Audit Logs")]
    end

    E <--> M
    E <--> N
    E <--> O
    I --> P

    I --> Q["REST API"]
    Q --> R["React Operator Dashboard"]
    R --> S["Operator Reviews Recommendation"]
    S --> T["Approved Schedule / Manual Override"]
    T --> U["Authorized Switching System<br/>Optional Integration"]
    U -. "Updated Feeder Status" .-> D
```

> **Safety note:** The switching-system connection is optional and intended for a later phase. The initial version should generate recommendations from simulated or imported feeder data and require operator approval before any real switching action.

### System workflow

1. **Collect data:** Obtain available supply, feeder demand, feeder criticality, and previous outage records.
2. **Calculate the shortage:** Determine how much demand exceeds the available supply.
3. **Run optimization:** Select feeder supply levels or shedding intervals while protecting critical loads and minimizing inequity.
4. **Validate the solution:** Check power limits, essential-service requirements, and switching restrictions.
5. **Display the recommendation:** Show the proposed allocation, expected shortage, fairness metrics, and reasons for each decision.
6. **Record the outcome:** Store the approved schedule and actual outage data for future optimization.

## 4. Recommended Technology Stack

| Component | Technology | Purpose |
|---|---|---|
| Frontend | React.js + Vite | Interactive operator dashboard |
| UI styling | Tailwind CSS or CSS | Tables, charts, status indicators |
| Backend | Python + FastAPI | REST APIs and business logic |
| Optimization | Python + Google OR-Tools | Constrained power allocation |
| Data analysis | Pandas + NumPy | Demand and outage analysis |
| Database | MySQL | Feeders, readings, history, schedules |
| Charts | Recharts | Supply-demand and fairness charts |
| Testing | Pytest + HTTPX | API and optimization testing |
| Deployment | Docker | Consistent application deployment |
| Version control | Git + GitHub | Source control and collaboration |

**Design decision:** Start with mathematical optimization rather than machine learning. The main challenge is allocating a known quantity of electricity fairly. Machine learning can be added later for demand or supply forecasting.

## 5. Core Optimization Logic

### 5.1 Calculate the power shortage

Let:

- `S` = total available power in MW.
- `D` = total requested demand in MW.
- `P_i` = power allocated to feeder `i`.

The total shortage is:

\[
\text{Shortage} = \max(0, D - S)
\]

**Example:** If the system has 10 MW available and feeders request 14 MW, it must manage a 4 MW shortage.

### 5.2 Assign feeder priority

Each feeder can receive a score based on:

- Critical services served.
- Minimum essential power requirements.
- Population or number of consumers affected.
- Historical outage duration and frequency.
- Availability of alternative supplies, where applicable.

An illustrative score is:

\[
Priority_i = 0.50C_i + 0.30F_i + 0.20E_i
\]

Where `C_i`, `F_i`, and `E_i` are normalized criticality, fairness, and essential-demand scores between 0 and 1. These weights are initial assumptions and should be calibrated with electricity-distribution experts.

### 5.3 Optimize the allocation

A suitable starting model is:

\[
\max \sum_{i=1}^{n} w_i P_i - \lambda \cdot \text{Inequity}
\]

Subject to:

\[
\sum_{i=1}^{n} P_i \leq S
\]

\[
0 \leq P_i \leq D_i
\]

Where:

- `D_i` = requested demand of feeder `i`.
- `P_i` = allocated power.
- `w_i` = importance of supplying feeder `i`.
- `lambda` = weight assigned to fairness.

In a practical implementation, model essential-service minimums, feeder operating limits, and switching constraints explicitly whenever they are known. If a shortage makes all critical minimums impossible to meet, the system should report infeasibility and request operator intervention instead of silently violating requirements.

### 5.4 Achieve fairness

The optimizer should consider accumulated outage minutes, outage frequency, and the distribution of interruptions across villages. It should not simply rotate outages in a fixed order or maximize a weighted score without checking whether the same communities are repeatedly burdened.

### 5.5 Generate explainable recommendations

| Output | Example |
|---|---|
| Available supply | 10 MW |
| Total demand | 14 MW |
| Power shortage | 4 MW |
| Recommended feeder allocation | MW allocated to each feeder |
| Critical-service status | Protected / At risk |
| Fairness assessment | Historical outage burden by village |
| Recommendation reason | Shortage, constraints, and fairness factors |
| Approval status | Pending operator review |

These values are illustrative. Actual allocations must be calculated from the input data.

## 6. Project Folder Structure

```text
rural-power-optimizer/
|
|-- frontend/
|   |-- src/
|   |   |-- components/
|   |   |   |-- SupplyOverview.jsx
|   |   |   |-- FeederTable.jsx
|   |   |   |-- PriorityBadge.jsx
|   |   |   |-- FairnessChart.jsx
|   |   |   `-- RecommendationPanel.jsx
|   |   |-- pages/
|   |   |   |-- Dashboard.jsx
|   |   |   |-- Feeders.jsx
|   |   |   |-- Optimization.jsx
|   |   |   `-- History.jsx
|   |   |-- services/
|   |   |   `-- api.js
|   |   |-- App.jsx
|   |   `-- main.jsx
|   |-- package.json
|   `-- Dockerfile
|
|-- backend/
|   |-- app/
|   |   |-- main.py
|   |   |-- api/
|   |   |   |-- feeders.py
|   |   |   |-- supply.py
|   |   |   |-- optimization.py
|   |   |   `-- history.py
|   |   |-- schemas/
|   |   |   |-- feeder.py
|   |   |   `-- allocation.py
|   |   |-- models/
|   |   |   |-- feeder.py
|   |   |   |-- reading.py
|   |   |   `-- outage.py
|   |   |-- services/
|   |   |   |-- data_ingestion.py
|   |   |   |-- priority.py
|   |   |   |-- fairness.py
|   |   |   `-- audit.py
|   |   |-- optimizer/
|   |   |   |-- objective.py
|   |   |   |-- constraints.py
|   |   |   `-- solver.py
|   |   `-- database/
|   |       |-- connection.py
|   |       `-- repositories.py
|   |-- tests/
|   |-- requirements.txt
|   `-- Dockerfile
|
|-- database/
|   `-- schema.sql
|-- simulator/
|   |-- generate_feeder_data.py
|   `-- simulate_shortage.py
|-- docker-compose.yml
|-- .env.example
|-- .gitignore
`-- README.md
```

### Responsibilities of key modules

- `data_ingestion.py`: Receives and validates feeder demand, supply, and status data.
- `priority.py`: Calculates feeder criticality and protection requirements.
- `fairness.py`: Calculates historical outage burden and fairness metrics.
- `objective.py`: Defines the optimization objective and trade-offs.
- `constraints.py`: Defines supply limits, critical-service requirements, and operational restrictions.
- `solver.py`: Runs the optimization model and returns a feasible allocation or reports infeasibility.
- `audit.py`: Records recommendations, approvals, overrides, and execution results.
- `simulate_shortage.py`: Creates repeatable scenarios without connecting to electrical infrastructure.

## 7. Step-by-Step Implementation Plan

### Phase 1 — Data and database (Week 1)

- Create sample feeder data for 10–20 villages.
- Store feeder demand, available supply, criticality, village details, and outage history in MySQL.
- Define realistic test cases for normal supply and shortage conditions.

**Deliverable:** Database schema and working sample dataset.

### Phase 2 — Backend APIs (Week 2)

- Build FastAPI endpoints for feeders, supply readings, and outage records.
- Add input validation and database operations.
- Implement a simulator to update supply and demand.

**Deliverable:** Functional backend with sample data.

### Phase 3 — Optimization engine (Weeks 3–4)

- Implement criticality scoring and historical outage fairness.
- Create the optimization objective and operational constraints.
- Generate recommended allocations and identify infeasible situations.

**Deliverable:** Tested optimization algorithm with explainable results.

### Phase 4 — Dashboard (Week 5)

- Develop the React dashboard with supply-demand summaries.
- Display feeder priorities, recommended allocations, and village outage history.
- Add recommendation review and approval screens.

**Deliverable:** End-to-end interactive application.

### Phase 5 — Testing and deployment (Week 6)

- Test extreme shortages, missing data, infeasible constraints, and repeated outage scenarios.
- Compare the optimizer with fixed rotational shedding.
- Deploy the prototype using Docker and prepare documentation.

**Deliverable:** Demonstrable project with test results and performance comparison.

*Estimated duration: six weeks for a student prototype, assuming the scope is limited to simulation, optimization, and dashboard development. Real utility integration will require additional work.*

## 8. Database Design

Start with these five core tables.

| Table | Important fields | Purpose |
|---|---|---|
| `villages` | `village_id`, `name`, `population` | Village details |
| `feeders` | `feeder_id`, `village_id`, `demand_mw`, `criticality`, `min_supply_mw` | Feeder characteristics and essential requirements |
| `supply_readings` | `reading_id`, `feeder_id`, `timestamp`, `demand_mw`, `available_supply_mw` | Time-series supply and demand |
| `outage_history` | `outage_id`, `feeder_id`, `start_time`, `end_time`, `duration_minutes` | Historical interruption burden |
| `allocation_results` | `result_id`, `timestamp`, `allocated_mw`, `recommended_action`, `approval_status` | Optimization recommendations and approval tracking |

For a robust implementation, also maintain optimization-run metadata and an audit log for operator overrides. Store timestamps consistently and link every allocation result to the specific input snapshot and model version used.

## 9. Backend API Design

| Method | Endpoint | Function |
|---|---|---|
| `GET` | `/api/feeders` | List feeders and their current status |
| `POST` | `/api/readings` | Submit or import supply-demand readings |
| `GET` | `/api/supply/summary` | Return available supply, demand, and shortage |
| `POST` | `/api/optimization/run` | Generate a new allocation recommendation |
| `GET` | `/api/optimization/{id}` | Retrieve an optimization result |
| `GET` | `/api/history/outages` | Retrieve historical outage records |
| `POST` | `/api/allocations/{id}/approve` | Approve a recommendation |
| `POST` | `/api/allocations/{id}/override` | Record an authorized manual override |

Protect operator endpoints with authentication and role-based access. Approval should verify that the recommendation is still valid for the latest feeder data.

## 10. Testing and Evaluation Strategy

The system must be evaluated against both electrical constraints and fairness outcomes.

| Test scenario | Expected result |
|---|---|
| Supply meets demand | All feasible requested demand is allocated |
| Moderate shortage | Limited power is allocated according to priorities and constraints |
| Critical feeder present | Essential-service requirements receive appropriate protection |
| Same village repeatedly shed | Historical outage burden influences subsequent decisions |
| Extreme shortage | Infeasible essential requirements are explicitly flagged |
| Missing or stale readings | Unsafe recommendations are blocked or flagged |
| Supply changes during calculation | Stale recommendations are rejected or recalculated |
| Manual override | Override is authorized and logged |

### Evaluation metrics

- **Critical-service interruption:** Total outage time for critical feeders.
- **Fairness:** Difference in normalized outage burden across villages.
- **Unserved energy:** Total requested energy not supplied, measured in MWh.
- **Allocation efficiency:** Whether available power is used within operational constraints.
- **Computation time:** Time taken to generate a feasible recommendation.

Compare the optimization system with a fixed rotational baseline using the same supply shortage, feeder priorities, and outage history. Do not evaluate success solely by the number of feeders kept online: feeders can serve different numbers of consumers and have different essential power requirements.

## 11. Development Checklist

- [x] Create MySQL schema and sample feeder data.
- [x] Build FastAPI data and feeder endpoints.
- [x] Build supply shortage simulator.
- [x] Implement criticality and fairness calculations.
- [x] Implement the OR-Tools optimization model.
- [x] Test against rotational load shedding.
- [x] Build React dashboard and charts.
- [x] Add approval, override, and audit functionality.
- [x] Run scenario tests and deploy with Docker.

## 12. Final Recommendation

Build the first version as a **simulation-driven, optimization-based decision-support system**. Use Python, FastAPI, OR-Tools, MySQL, and React to deliver a complete working prototype before attempting real-time utility integration.

The strongest demonstration will be a side-by-side comparison: give both a fixed rotational policy and your optimizer the same supply shortage, feeder priorities, and outage history, then show whether the optimized approach reduces critical-service disruption and distributes the outage burden more fairly.

This comparison will demonstrate the project's core contribution more convincingly than a dashboard alone.
