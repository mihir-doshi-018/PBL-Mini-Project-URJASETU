# UrjaSetu — Live Demonstration Guide

Follow this step-by-step script to run and demonstrate UrjaSetu cleanly.

---

## 1. Pre-Demo Setup & Verification

From the project root (`c:\Users\yugal\OneDrive\Desktop\PBL`):

1. **Ensure the Sangli dataset (`villages.csv`) is loaded** *(already seeded in `rural_power.db`; re-run anytime to reset)*:
   ```powershell
   python simulator/import_villages_csv.py --csv villages.csv
   ```
   Expected output: `763` villages, `1,844` feeders (`348` critical, `396` smart-meter limited).

2. **Run the automated test suite**:
   ```powershell
   python -m pytest backend/tests -v
   ```
   Expected output: `23 passed`.

3. **Start Backend & Frontend** (in two PowerShell terminals, or one combined command):
   - **Terminal 1 (Backend — `http://127.0.0.1:8000`)**:
     ```powershell
     cd backend
     python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
     ```
   - **Terminal 2 (Frontend — `http://localhost:5173/`)**:
     ```powershell
     cd frontend
     npm run dev
     ```
   - Open **`http://localhost:5173/`** in your browser.

---

## 2. 5-Minute Live Demo Walkthrough

### Step 1: Substation Scope & Supply Deficit (`Dispatch Overview` tab)
1. Point out the **Taluka Selector** at the top-right of *Substation Supply & Load Balance* (default: **Atpadi**, `58 villages` / `123 feeders`, `~64 MW` peak demand).
2. Show the 4 telemetry KPIs: **Aggregated Demand**, **Available Generation**, **Active Deficit**, and **Grid Frequency**.
3. Click **`Severe Drought (55%)`** or drag the **What-if Supply** slider to simulate an unexpected drop in hydro generation.
   - **What to highlight**: The comparison table updates live in milliseconds without mutating history.

### Step 2: Prove Critical Protection vs. Rotational Shedding
1. Look at the **Schedule Comparison** table directly below:
   - **UrjaSetu Optimizer (`SCIPY_HIGHS_MILP`)** protects **100% of critical facilities** (Primary Health Centers & Drinking Water Schemes), while **Fixed Rotational Baseline** drops critical facilities blindly in feeder order.
   - Point out the **Delta** column showing `+N protected` critical facilities and the **Gini / Fairness Index** comparison.

### Step 3: Tune Weights, Run & Persist, and Show Closed-Loop Anti-Starvation
1. In **Dispatch Weights & Schedule Approval**, adjust **Historical Outage Weight (`w_f`)** (e.g., from `0.30` to `0.60`) and click **`Run & Record Schedule`**.
2. Notice a persisted `OPT_XXXXXXXX` Run ID appears with status `PENDING`.
3. Scroll down to **Village Equity & Cumulative Outage Burden** and **Feeder Allocation Matrix**:
   - Show how **critical feeders** are strictly `ONLINE` at full demand (never brownout-throttled).
   - Show how **smart-meter domestic feeders** display `CURTAILED` (`Smart-meter throttled ...`), whereas standard non-critical breakers show either `ONLINE` or `SHED` (`Breaker OFF`).
   - Click **`Run & Record Schedule`** a second time under the same shortage to demonstrate that previously shed villages accumulate outage debt and shift priority.

### Step 4: Operator Override & Audit Trail
1. In the **Feeder Allocation Matrix**, click **`Override`** on any energized non-critical feeder and reduce its allocation (e.g. for line maintenance), enter a reason, and click **`Apply Override`**.
   - **Bonus check**: Try setting an override higher than available substation supply—the backend rejects it (`400`) to protect grid balance.
2. Click **`Approve & Dispatch`** to finalize a run.
3. Switch to the **`Audit & Outages`** tab in the top navigation bar:
   - Show **Dispatch Runs** (`OPT_...` history), **Audit Log** (`GENERATED`, `OVERRIDDEN`, `APPROVED` with operator name & notes), and **Outage Events** (tagged with `OPTIMIZATION_RUN:<id>`).

### Step 5: Asset Registry & Solver Sandbox
1. Open **`Feeder Registry`** to filter the imported Sangli feeders by district/search and show `Demand` vs `Min Safe` MW.
2. Open **`Solver Sandbox`** to show the clean mathematical formulation alongside an interactive testbench comparing `Constrained Optimizer` vs. `Rotational Baseline` at any custom supply level.

---

## 3. Optional API / CLI Demo Checks

If judges or reviewers want to see the **Rolling-Horizon Multi-Period MILP** (switching limits + supply uncertainty buffer) via Swagger (`http://127.0.0.1:8000/docs`) or PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/optimization/horizon" `
  -ContentType "application/json" `
  -Body '{"taluka":"Atpadi","supply_forecast_mw":[42,38,35,40],"supply_uncertainty_mw":[2,2,2,2],"robustness_gamma":1.0,"start_hour":6}'
```

This returns a 4-hour optimal switching schedule with `total_switches`, per-slot `effective_supply_mw`, `fairness_index`, and `critical_protected_count`.
