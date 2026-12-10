# UrjaSetu: Power Allocation & Intelligent Load Shedding Algorithms and Logic

> **Document Version:** 1.0.0  
> **System:** UrjaSetu Rural Power Distribution Decision Support System  
> **Optimization Core:** SciPy HiGHS Linear Programming (LP / MILP)  
> **Status:** Production Reference Documentation  

---

## 1. Executive Summary & Problem Formulation

In rural electricity distribution systems—especially across agricultural regions vulnerable to El Niño droughts and hydroelectric deficits—power supply frequently drops below aggregated feeder demand. 

Conventional distribution management relies on **Static Rotational Load Shedding (Round-Robin)**:
- Feeders are cut off sequentially in static batches.
- Critical services (primary healthcare centers, drinking water lift pumping stations, vaccine cold-chains) are routinely cut along with domestic or commercial feeders.
- Feeders with high population densities or repeat recent outages suffer disproportionate outage burdens (**starvation effect**).

**UrjaSetu** replaces arbitrary rotational disconnection with a **Multi-Objective Constrained Optimization System** that guarantees:
1. **Critical Infrastructure Protection:** Hard mathematical lower-bound constraints for lifecritical feeders (hospitals, water pumps).
2. **Anti-Starvation Equity:** Outage memory tracking to ensure historical outage burden is penalized, equalizing cumulative service across all rural villages.
3. **Transparent Explainability:** Every kilowatt allocated or shed is paired with deterministic audit reasoning for the substation operator.

---

## 2. End-to-End Pipeline Architecture

The optimization pipeline runs on demand or automatically whenever grid frequency or available supply changes:

```mermaid
flowchart TD
    A["Grid Supply Reading (MW)<br/>& Outage History DB"] --> B["Feeder Ingestion & Parameter Extraction"]
    B --> C["Priority & Burden Scoring Engine"]
    
    subgraph Scoring["1. Priority & Anti-Starvation Scoring"]
        C --> C1["Compute Criticality Score (C_i)"]
        C --> C2["Compute Historical Outage Burden (F_i)"]
        C --> C3["Compute Essential Demand Ratio (E_i)"]
        C1 & C2 & C3 --> C4["Composite Feeder Priority Score"]
    end
    
    C4 --> D["LP Model Formulation"]
    
    subgraph Optimization["2. Mathematical Optimization Core"]
        D --> D1["Build Objective Coefficients: -w_i"]
        D --> D2["Build Capacity & Boundary Constraints"]
        D --> D3["Check Critical Supply Feasibility"]
        D2 & D3 --> D4["SciPy HiGHS Solver Execution"]
        D4 --> D5{"Solver Converged?"}
        D5 -- "Yes" --> D6["Extract Optimal Power Vector P_i"]
        D5 -- "No / Infeasible" --> D7["Emergency Proportional Fallback"]
    end

    D6 & D7 --> E["Explainability & Fairness Metrics Engine"]
    
    subgraph Analytics["3. Post-Processing & Verification"]
        E --> E1["Generate Rule-Based Decision Justifications"]
        E --> E2["Calculate Village Gini Inequality & Fairness Index"]
        E --> E3["Run Rotational Baseline for Comparison"]
    end

    E1 & E2 & E3 --> F["Operator Review Dashboard<br/>(Approve / Manual Override)"]
    F --> G["Persist Run & Audit Trail to Database"]
```

---

## 3. Mathematical Model & Optimization Formulation

The load shedding problem is formulated as a **Continuous Bounded Linear Program (LP)** solved via the **HiGHS (High-Performance Dual Simplex / Interior Point)** algorithm.

### 3.1 Sets and Indices
- $N = \{1, 2, \dots, n\}$: Set of all distribution feeders connected to the rural substation.
- $V = \{1, 2, \dots, m\}$: Set of distinct villages/habitations served.
- $N_v \subseteq N$: Subset of feeders servicing village $v \in V$.
- $N_{\text{crit}} \subseteq N$: Subset of feeders flagged as critical infrastructure (`is_critical = 1`).

### 3.2 System Parameters & Input Data

| Notation | Code Variable | Description | Units / Range |
|---|---|---|---|
| $S$ | `available_supply_mw` | Total electrical supply available at the substation | $\text{MW} \ge 0$ |
| $D_i$ | `demand_mw` | Active requested demand on feeder $i$ | $\text{MW} > 0$ |
| $M_i$ | `min_supply_mw` | Minimum operational threshold for essential equipment | $\text{MW} \ge 0$ |
| $C_i$ | `criticality` | Base criticality index of feeder facility type | $[0.0, 1.0]$ |
| $T_i$ | `historical_minutes` | Cumulative outage duration experienced by feeder $i$ | $\text{minutes} \ge 0$ |
| $K_i$ | `is_critical` | Indicator if feeder is strictly critical | $\{0, 1\}$ |
| $w_c$ | `criticality_weight` | Tunable weight for base criticality (default: 0.50) | $[0.0, 1.0]$ |
| $w_f$ | `fairness_weight` | Tunable weight for anti-starvation history (default: 0.30) | $[0.0, 1.0]$ |
| $w_e$ | `essential_weight` | Tunable weight for essential ratio (default: 0.20) | $[0.0, 1.0]$ |
| $\lambda$ | `lambda_fairness` | Objective bonus multiplier for historical equity (default: 0.45) | $\ge 0$ |

### 3.3 Decision Variables
- $P_i \in \mathbb{R}$: Power allocated to feeder $i$ (in $\text{MW}$).

### 3.4 Derived Quantities
- Total system demand:
  $$D_{\text{total}} = \sum_{i \in N} D_i$$
- System power deficit (shortage):
  $$\text{Shortage} = \max\left(0.0, D_{\text{total}} - S\right)$$
- Curtailed (shed) power per feeder:
  $$\text{Curtailed}_i = D_i - P_i$$

---

## 4. Feeder Scoring & Priority Logic

Before formulating the LP objective, every feeder receives a multi-criteria priority score that accounts for facility classification, emergency demand ratios, and cumulative past outages.

### 4.1 Historical Outage Burden / Anti-Starvation Factor ($F_i$)
To prevent the same feeder or village from repeatedly taking the brunt of load shedding, the system normalizes past outage duration against the maximum outage observed across the network:

$$F_i = \begin{cases} \min\left(1.0, \frac{T_i}{\max_{j \in N} T_j}\right), & \text{if } \max_{j \in N} T_j > 0 \\ 0.0, & \text{otherwise} \end{cases}$$

- A feeder with prolonged historical blackouts has $F_i \to 1.0$, substantially increasing its priority to receive power in the current cycle.
- A feeder that has enjoyed continuous power has $F_i \to 0.0$, making it a prime candidate for curtailment when shedding is necessary.

### 4.2 Essential Demand Ratio ($E_i$)
$$E_i = \min\left(1.0, \frac{M_i}{D_i}\right)$$
This measures the proportion of a feeder's load that directly powers non-negotiable critical components (e.g., intensive care backup, water pumping motors).

### 4.3 Composite Feeder Priority Score ($\text{Priority}_i$)
$$\text{Priority}_i = (w_c \cdot C_i) + (w_f \cdot F_i) + (w_e \cdot E_i)$$
*Subject to normalization condition:* $w_c + w_f + w_e = 1.0$.

### 4.4 Feeder Type Tiering Matrix

| Feeder Classification | Default $C_i$ | Typical $M_i / D_i$ | Strict Protection ($K_i$) | Shedding Policy |
|---|:---:|:---:|:---:|---|
| **HOSPITAL_EMERGENCY** | $0.92 - 0.98$ | $0.55 - 0.65$ | **Yes (1)** | Never shed if $S \ge \sum M_{\text{crit}}$. Guaranteed $\ge M_i$. |
| **DRINKING_WATER** | $0.88 - 0.90$ | $0.50 - 0.65$ | **Yes (1)** | Guaranteed lifeline supply to run purification & lift pumps. |
| **DOMESTIC_RURAL** | $0.50$ | $0.00$ | No (0) | Curtailed dynamically or shared based on fairness score $F_i$. |
| **COMMERCIAL** | $0.42$ | $0.00$ | No (0) | Curtailed prior to domestic residential circuits during shortages. |
| **AGRICULTURAL_PUMP** | $0.32 - 0.35$ | $0.00$ | No (0) | Shifted/shed during peak deficits; scheduled for off-peak supply. |

---

## 5. Linear Programming (LP) Formulation

### 5.1 Objective Function
The optimization maximizes the total priority-weighted and equity-incentivized power delivered:

$$\max \sum_{i \in N} W_i \cdot P_i$$

Where the total allocation coefficient $W_i$ is defined as:
$$W_i = \text{Priority}_i + (\lambda \cdot F_i)$$

Since numerical solvers like `scipy.optimize.linprog` minimize $c^T x$, the problem is cast as:
$$\min_{P} \sum_{i \in N} c_i \cdot P_i, \quad \text{where } c_i = -W_i$$

### 5.2 System Constraints

#### Constraint 1: Conservation of Power / Total Supply Capacity
The sum of power allocated across all feeders cannot exceed the available supply at the substation bus:

$$\sum_{i=1}^n P_i \le S$$

In standard matrix form:
$$A_{\text{ub}} = \begin{bmatrix} 1 & 1 & \dots & 1 \end{bmatrix}_{1 \times n}, \quad b_{\text{ub}} = [S]$$

#### Constraint 2: Feeder Demand Upper Bound
No feeder can receive more power than its active requested demand:

$$P_i \le D_i \quad \forall i \in N$$

#### Constraint 3: Non-Negativity & Critical Lower Bound
For any non-critical feeder, power allocation cannot be negative:
$$P_i \ge 0 \quad \forall i \notin N_{\text{crit}}$$

For critical feeders ($i \in N_{\text{crit}}$), the system enforces a strict lower bound equal to its essential operational demand $M_i$:
$$P_i \ge M_i \quad \forall i \in N_{\text{crit}}$$

Thus, the variable bounds for variable $P_i$ are:
$$\text{Bounds}_i = [lb_i, ub_i]$$
$$\text{where } lb_i = \begin{cases} M_i, & \text{if } K_i = 1 \text{ and } \text{critical feasible} \\ 0.0, & \text{otherwise} \end{cases}$$
$$\text{and } ub_i = D_i$$

---

## 6. Infeasibility Handling & Safety Fallback Logic

### 6.1 Critical Feasibility Condition
A mathematical conflict occurs if the available grid supply $S$ is strictly less than the sum of all critical minimum supplies:

$$\text{Total Critical Demand } M_{\text{total, crit}} = \sum_{i \in N_{\text{crit}}} M_i$$

$$\text{Critical Deficit Condition: } S < M_{\text{total, crit}}$$

```mermaid
flowchart TD
    A["Check Total Supply: S"] --> B{"S >= sum(M_crit)?"}
    B -- "Yes (Feasible)" --> C["Apply Strict Lower Bounds: lb_i = M_i for critical"]
    B -- "No (Critical Deficit)" --> D["Issue CRITICAL DEFICIT Warning"]
    D --> E["Relax Lower Bounds: lb_i = 0.0"]
    E --> F["HiGHS Solves with Priority Weighting"]
    C --> G["HiGHS Solves with Protected Minimums"]
    F --> H{"Solver Success?"}
    G --> H
    H -- "Yes" --> I["Apply Optimal Allocations P_i"]
    H -- "No" --> J["Emergency Proportional Fallback"]
```

#### Relaxation Protocol:
1. When $S < M_{\text{total, crit}}$, enforcing $P_i \ge M_i$ causes empty feasible space ($\sum lb_i > S \implies \text{Infeasible}$).
2. The optimizer automatically emits a structured alert:
   > `"CRITICAL DEFICIT: Available supply (X MW) is less than the minimum essential demand (Y MW). Critical minimum guarantees relaxed to avoid complete grid collapse."`
3. The lower bounds are gracefully relaxed to $lb_i = 0.0$.
4. Because critical feeders retain higher objective weights $W_i \gg W_{\text{non-critical}}$, the solver allocates whatever limited power exists to the highest-priority critical loads first without crashing.

### 6.2 Emergency Proportional Fallback
If the mathematical solver encounters an unexpected numeric exception, degeneracy, or OS solver failure, UrjaSetu activates a deterministic **Proportional Fallback**:

$$R = \begin{cases} \min\left(1.0, \frac{S}{D_{\text{total}}}\right), & \text{if } D_{\text{total}} > 0 \\ 0.0, & \text{otherwise} \end{cases}$$

$$P_i^{\text{fallback}} = D_i \times R \quad \forall i \in N$$

This ensures the electrical distribution substation software never experiences a hard crash during live operations.

---

## 7. Anti-Starvation & Regional Equity Evaluation

To verify whether load shedding is equitable across rural geography, UrjaSetu calculates village-level aggregation and economic distribution metrics after every optimization run.

### 7.1 Village Curtailment Aggregation
For each village $v \in V$:
- Total requested village demand: $D_v = \sum_{i \in N_v} D_i$
- Total supplied village power: $P_v = \sum_{i \in N_v} P_i$
- Total curtailed village power: $U_v = \sum_{i \in N_v} (D_i - P_i)$
- **Village Curtailment Fraction ($Y_v$):**
  $$Y_v = \begin{cases} \frac{U_v}{D_v}, & \text{if } D_v > 0 \\ 0.0, & \text{otherwise} \end{cases}$$
- **Village Service Ratio:**
  $$\text{Service Ratio}_v = 1.0 - Y_v = \frac{P_v}{D_v}$$

### 7.2 Gini Coefficient of Curtailment ($G$)
The Gini coefficient measures inequality of the unserved energy burden across all villages:

Let $(Y_{(1)}, Y_{(2)}, \dots, Y_{(m)})$ be the village curtailment fractions sorted in non-decreasing order ($Y_{(1)} \le Y_{(2)} \le \dots \le Y_{(m)}$).

$$G = \frac{2 \sum_{k=1}^m k \cdot Y_{(k)} - (m + 1) \sum_{k=1}^m Y_{(k)}}{m \sum_{k=1}^m Y_{(k)}}$$

- $G = 0.0$: **Perfect Equality** (every village experiences the exact same fraction of load curtailment).
- $G = 1.0$: **Total Inequity** (one single village absorbs 100% of the entire region's load shedding).

### 7.3 System Fairness Index
$$\text{Fairness Index} = 1.0 - G$$
- A higher score ($\to 1.0$) confirms optimal anti-starvation performance.

### 7.4 Regional Burden Standard Deviation
$$\sigma_{\text{burden}} = \sqrt{\frac{1}{m} \sum_{v \in V} \left(Y_v - \bar{Y}\right)^2}$$

---

## 8. Rule-Based Explainability (XAI) Engine

Substation operators must never be presented with a "black-box" decision. Every feeder allocation $P_i$ is mapped through an explainability decision tree:

```mermaid
flowchart TD
    A["Feeder Allocation P_i"] --> B{"is_critical == True?"}
    
    B -- "Yes" --> C{"P_i >= min_supply?"}
    C -- "Yes" --> D{"P_i >= demand?"}
    D -- "Yes" --> E["'Protected: Essential {type} fully powered (Priority: {p_score})'"]
    D -- "No" --> F["'Essential service protected with minimum required power of {min_sup} MW'"]
    C -- "No" --> G["'WARNING: Severe shortage prevents meeting minimum supply ({min_sup} MW)'"]
    
    B -- "No" --> H{"P_i <= 0.05 MW (Shed)?"}
    H -- "Yes" --> I{"fairness_score < 0.3?"}
    I -- "Yes" --> J["'Shed to protect critical loads. Feeder had low historical outage burden ({mins} mins)'"]
    I -- "No" --> K["'Shed due to extreme overall system deficit'"]
    
    H -- "No" --> L{"curtailed > 0?"}
    L -- "Yes" --> M["'Partially supplied ({alloc}/{req} MW) balancing regional rural equity'"]
    L -- "No" --> N["'Fully supplied at requested {req} MW (Score: {p_score})'"]
```

---

## 9. Comparative Algorithm: Static Rotational Load Shedding

To quantify real-world improvements, UrjaSetu implements a side-by-side **Rotational Baseline Solver** (`solve_rotational_baseline`).

### 9.1 Status-Quo Sequential Logic
1. Start with available supply $S_{\text{rem}} = S$.
2. Iterate through feeders in fixed physical sequence index $i = 1, 2, \dots, n$:
   - If $S_{\text{rem}} \ge D_i$:
     $$P_i = D_i, \quad S_{\text{rem}} \leftarrow S_{\text{rem}} - D_i$$
   - Else if $S_{\text{rem}} > 0.1 \text{ MW}$:
     $$P_i = S_{\text{rem}}, \quad S_{\text{rem}} \leftarrow 0.0$$
   - Else:
     $$P_i = 0.0 \quad (\text{Feeder is completely shed})$$
3. Critical feeders, minimum equipment limits, and historical burden are **ignored**.

### 9.2 Comparative Evaluation Metrics
When running `/api/optimization/compare`, the platform benchmarks:

$$\Delta \text{Critical Saved} = \text{Critical Protected}_{\text{UrjaSetu}} - \text{Critical Protected}_{\text{Rotational}}$$

$$\Delta \text{Fairness Boost} = \text{Fairness Index}_{\text{UrjaSetu}} - \text{Fairness Index}_{\text{Rotational}}$$

$$\Delta \text{Gini Reduction} = G_{\text{Rotational}} - G_{\text{UrjaSetu}}$$

---

## 10. Human-in-the-Loop & Operator Override Workflow

UrjaSetu operates as a **Level 3 Decision Support System** (Human-in-the-Loop):

```mermaid
sequenceDiagram
    autonumber
    actor Operator as Substation Operator
    participant API as FastAPI Backend
    participant Solver as HiGHS Optimizer
    participant DB as System Database

    Operator->>API: POST /api/optimization/run (Supply MW, Weights)
    API->>Solver: solve_optimal_allocation(feeders, supply)
    Solver-->>API: Return P_i, Fairness Metrics, Explainability
    API->>DB: Save result with status = 'PENDING'
    API-->>Operator: Display Recommended Schedule & Visual Diffs
    
    alt Operator Accepts Recommendation
        Operator->>API: POST /api/allocations/{id}/approve (Operator ID, Notes)
        API->>DB: Update status = 'APPROVED'
        API-->>Operator: Confirmation & Switch Command Authorization
    else Operator Requires Manual Override
        Operator->>API: POST /api/allocations/{id}/override (Feeder ID, Override MW, Reason)
        API->>DB: Record Override, Audit Log with Reason
        API-->>Operator: Updated Schedule Reflected
    end
```

---

## 11. Concrete Worked Example (Numerical Walkthrough)

### Scenario Setup
- **Substation Available Supply ($S$):** $6.00\text{ MW}$
- **3 Villages with 4 Feeders requesting a total of $7.50\text{ MW}$:**
  - Feeder 1 (`HOSP`): Hospital, Demand = $1.50\text{ MW}$, Min Supply = $1.00\text{ MW}$, $C_1 = 0.98$, Past Outage = $10\text{ min}$
  - Feeder 2 (`WATER`): Water Lift, Demand = $1.00\text{ MW}$, Min Supply = $0.60\text{ MW}$, $C_2 = 0.90$, Past Outage = $30\text{ min}$
  - Feeder 3 (`DOMESTIC`): Village Homes, Demand = $2.00\text{ MW}$, Min Supply = $0.00\text{ MW}$, $C_3 = 0.50$, Past Outage = $120\text{ min}$
  - Feeder 4 (`AGRI`): Agri Pumps, Demand = $3.00\text{ MW}$, Min Supply = $0.00\text{ MW}$, $C_4 = 0.35$, Past Outage = $20\text{ min}$
- **Shortage:** $7.50 - 6.00 = 1.50\text{ MW}$ deficit.

### Step 1: Priority Scoring
- $\max_j T_j = 120\text{ min}$.
- Feeder 3 (Domestic) has suffered heavy outages: $F_3 = 120/120 = 1.00$.
- Feeder 1 (Hospital): $F_1 = 10/120 = 0.083$, $E_1 = 1.0/1.5 = 0.667$.
  $$\text{Priority}_1 = (0.50 \times 0.98) + (0.30 \times 0.083) + (0.20 \times 0.667) = 0.490 + 0.025 + 0.133 = 0.648$$
- Feeder 3 (Domestic): $F_3 = 1.00$, $E_3 = 0.0$.
  $$\text{Priority}_3 = (0.50 \times 0.50) + (0.30 \times 1.00) + (0.20 \times 0.0) = 0.250 + 0.300 = 0.550$$
- Feeder 4 (Agri): $F_4 = 20/120 = 0.167$, $E_4 = 0.0$.
  $$\text{Priority}_4 = (0.50 \times 0.35) + (0.30 \times 0.167) + 0 = 0.175 + 0.050 = 0.225$$

### Step 2: Solver Output vs. Rotational Baseline Comparison

| Feeder | Demand | Min Req | Rotational Baseline Allocation | UrjaSetu Optimizer Allocation | UrjaSetu Justification |
|---|:---:|:---:|:---:|:---:|---|
| **FDR_1 (Hospital)** | $1.50\text{ MW}$ | $1.00\text{ MW}$ | $1.50\text{ MW}$ (Full) | **$1.50\text{ MW}$ (Full)** | Essential hospital service fully protected ($P_1 \ge M_1$). |
| **FDR_2 (Water)** | $1.00\text{ MW}$ | $0.60\text{ MW}$ | $1.00\text{ MW}$ (Full) | **$1.00\text{ MW}$ (Full)** | Essential water pumping fully protected ($P_2 \ge M_2$). |
| **FDR_3 (Domestic)** | $2.00\text{ MW}$ | $0.00\text{ MW}$ | $2.00\text{ MW}$ (Full) | **$2.00\text{ MW}$ (Full)** | High priority protected due to high past outage burden ($120\text{ min}$). |
| **FDR_4 (Agri)** | $3.00\text{ MW}$ | $0.00\text{ MW}$ | $1.50\text{ MW}$ (Partial cutoff) | **$1.50\text{ MW}$ (Curtailed)** | Curtailed during peak deficit; low historical burden ($20\text{ min}$). |

*Now consider when supply drops to $2.0\text{ MW}$:*
- **Rotational Baseline:** Feeder 1 gets $1.50\text{ MW}$, Feeder 2 gets $0.50\text{ MW}$ (below its minimum $0.60\text{ MW}$ pump threshold—**water supply fails**), Feeders 3 & 4 are cut off.
- **UrjaSetu:** Feeder 1 allocated $1.00\text{ MW}$ (meets minimum), Feeder 2 allocated $0.60\text{ MW}$ (meets minimum), Feeder 3 gets remaining $0.40\text{ MW}$. **Both critical services survive.**

---

## 12. Summary of Algorithmic Complexity & Execution Performance

- **Solver Type:** Dual Simplex / Interior-point LP (HiGHS via SciPy).
- **Time Complexity:** Average-case polynomial time $\mathcal{O}(n^{1.5} \cdot L)$ where $n$ is number of feeders (typically $10 - 100$ per substation).
- **Observed Execution Latency:** **$1.5\text{ ms} - 4.5\text{ ms}$** on standard x86 CPU.
- **Deterministic Reliability:** Convex optimization guarantees that any solution found is the global mathematical optimum.

---
*UrjaSetu Engine Documented by Engineering & Research Team.*

