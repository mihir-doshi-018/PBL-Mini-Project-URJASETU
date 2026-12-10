# URJASETU ⚡
### AI-Based Fair Power Allocation and Intelligent Load Shedding for Rural Electricity Distribution

UrjaSetu (Bridge of Energy) is an optimization-based decision-support system designed to ensure fair electricity distribution during power shortages. It uses mathematical optimization (LP/MILP) with the HiGHS solver to prioritize critical infrastructure, minimize unequal power interruptions, and generate transparent feeder-wise allocation recommendations.

## Key Features

- **Fair Power Allocation:** Distributes available electricity based on feeder demand and priority.
- **Critical Infrastructure Protection:** Prioritizes rural hospitals and drinking water pumping stations.
- **Anti-Starvation Mechanism:** Considers historical outage durations and interruption frequency.
- **Intelligent Load Shedding:** Generates optimized allocation recommendations during electricity shortages.
- **Explainable Decisions:** Provides transparent allocation results and optimization details.
- **Historical Monitoring:** Maintains feeder and outage information for comparison and analysis.
- **Operator Dashboard:** Provides a centralized interface for monitoring and managing allocations.

## System Architecture

```mermaid
flowchart TD
    A["Smart Meters / SCADA / CSV Data"]
    B["Weather & Supply Information"]
    C["Historical Outage Records"]

    A --> D["FastAPI Backend"]
    B --> D
    C --> E["Database"]

    D --> F["Demand & Supply Analysis"]
    E --> G["Historical Fairness Analysis"]

    F --> H["HiGHS Optimization Engine"]
    G --> H

    H --> I["Constraint Validation"]
    I --> J["Allocation Recommendations"]
    J --> K["REST API"]
    K --> L["React Operator Dashboard"]

    J --> E
```

## Optimization Workflow

```mermaid
flowchart TD
    A(["Start"]) --> B["Collect Feeder Demand & Available Supply"]
    B --> C["Retrieve Historical Outage Data"]
    C --> D["Identify Critical Infrastructure"]
    D --> E["Calculate Allocation Constraints"]
    E --> F["Execute HiGHS Optimization"]
    F --> G{"Optimal Solution Found?"}
    G -->|Yes| H["Validate Allocation"]
    G -->|No| I["Report Infeasible / Solver Status"]
    H --> J["Generate Feeder-wise Recommendations"]
    J --> K["Display Results on Dashboard"]
    I --> K
    K --> L(["End"])
```

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js, Vite, Vanilla CSS |
| Backend | Python 3.11, FastAPI |
| API Server | Uvicorn |
| Validation | Pydantic |
| Optimization | SciPy HiGHS (LP/MILP) |
| Database | SQLite / MySQL |
| Icons | Lucide Icons |

## Optimization Approach

UrjaSetu uses Linear Programming and Mixed-Integer Linear Programming to determine feeder-wise electricity allocation.

The optimization considers:

- Available electricity supply.
- Individual feeder demand.
- Critical infrastructure requirements.
- Historical outage duration.
- Previous interruption frequency.

The objective is to minimize unmet demand and historical allocation inequality while respecting available supply and critical infrastructure constraints.

## Installation & Setup

### Prerequisites
- Python 3.10+
- Node.js 18+
- npm

### Backend

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend API documentation: http://127.0.0.1:8000/docs

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Dashboard: http://127.0.0.1:5173/

## Testing

Run the available API tests using the project's test suite:

```bash
python -c "import sys; from pathlib import Path; sys.path.insert(0, 'backend'); from tests.test_api import test_health_check, test_list_feeders, test_supply_summary, test_run_optimization, test_compare_optimization, test_outage_history; test_health_check(); test_list_feeders(); test_supply_summary(); test_run_optimization(); test_compare_optimization(); test_outage_history(); print('ALL API TESTS PASSED!')"
```

## Future Scope

- Machine learning-based electricity demand forecasting.
- Real-time SCADA integration.
- Renewable energy and battery storage integration.
- GIS-based feeder visualization.
- Advanced fairness optimization.
- Digital twin-based distribution simulation.

## Project Vision

**Electricity shortages may be unavoidable, but unfair electricity distribution should not be.**

UrjaSetu aims to make rural electricity distribution more equitable, transparent, and reliable through intelligent mathematical optimization.

---

**Project:** URJASETU  
**Domain:** Artificial Intelligence / Optimization / Smart Energy Distribution
