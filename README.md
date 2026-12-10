# URJASETU

AI-Based Fair Power Allocation and Intelligent Load Shedding for Rural Electricity Distribution.

## Overview
UrjaSetu ("Bridge of Energy") is an optimization-based decision-support system designed to manage rural power distribution shortages with mathematical fairness and guaranteed critical infrastructure protection. 

During droughts (such as El Niño conditions) that constrain hydroelectric generation, conventional distribution operators often resort to manual or fixed rotational load shedding. These conventional methods inadvertently disconnect hospitals, drinking water lift pumping stations, and repeatedly penalize the same vulnerable villages. 

UrjaSetu replaces arbitrary rotation with **multi-objective mathematical linear programming (HiGHS / MILP)** to balance:
1. **Critical Service Protection**: Unconditional priority and minimum essential power constraints for rural healthcare clinics and drinking water lift pumps.
2. **Anti-Starvation Fairness**: Incorporating cumulative historical outage duration and interruption frequencies to prevent regional load shedding inequity.
3. **Transparent Explainability**: Clear, auditable decision justifications for every feeder allocation.

---

## System Architecture

```mermaid
flowchart TD
    A["Feeder Data Sources<br/>Smart Meters / SCADA / CSV Simulator"]
    B["Weather and Supply Data<br/>Available MW / Drought Indicators"]
    C["Historical Outage Records"]

    A --> D["FastAPI Ingestion & Validation"]
    B --> D
    C --> E["Database & History Service"]

    subgraph Backend["Backend - Python FastAPI & HiGHS Solver"]
        D --> F["Demand & Supply Analysis"]
        E --> G["Optimization Engine"]
        F --> G
        G --> H["Constraint & Safety Validator"]
        H --> I["Recommendation & Audit Service"]
    end

    subgraph Database["Database - SQLite / MySQL"]
        M[("Feeders & Villages")]
        N[("Demand & Supply Readings")]
        O[("Outage History")]
        P[("Allocations & Audit Logs")]
    end

    E <--> M
    E <--> N
    E <--> O
    I --> P

    I --> Q["REST API"]
    Q --> R["React Operator Dashboard"]
```

---

## Tech Stack
- **Frontend**: React.js, Vite, Vanilla CSS, Lucide Icons
- **Backend**: Python 3.11, FastAPI, Uvicorn, Pydantic
- **Optimization**: SciPy HiGHS (Linear Programming / MILP)
- **Database**: SQLite (built-in default) / MySQL (supported)

---

## Quickstart

### 1. Prerequisites
- Python 3.10+
- Node.js 18+

### 2. Backend Setup
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API Documentation will be available at `http://127.0.0.1:8000/docs`.

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Dashboard will be available at `http://127.0.0.1:5173/`.

### 4. Running Tests
```bash
python -c "import sys; from pathlib import Path; sys.path.insert(0, 'backend'); from tests.test_api import test_health_check, test_list_feeders, test_supply_summary, test_run_optimization, test_compare_optimization, test_outage_history; test_health_check(); test_list_feeders(); test_supply_summary(); test_run_optimization(); test_compare_optimization(); test_outage_history(); print('ALL API TESTS PASSED!')"
```
