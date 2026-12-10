import React, { useState } from 'react';
import { api } from '../services/api';

export default function Optimization() {
  const [testResult, setTestResult] = useState(null);
  const [running, setRunning] = useState(false);
  const [supplyInput, setSupplyInput] = useState(14.0);

  const runSimulation = async (algorithm) => {
    try {
      setRunning(true);
      const res = await api.runOptimization({
        available_supply_mw: supplyInput,
        criticality_weight: 0.5,
        fairness_weight: 0.3,
        essential_demand_weight: 0.2,
        strict_critical_protection: true,
        algorithm: algorithm,
      });
      setTestResult(res);
    } catch (err) {
      alert(`Error running optimization: ${err.message}`);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div>
      <section className="card">
        <div className="card-header">
          <div>
            <h1 className="card-title">Solver Formulation &amp; Sandbox</h1>
            <p className="card-subtitle">
              Test constrained HiGHS optimization vs. sequential rotational load shedding at custom supply levels
            </p>
          </div>
          <span className="badge badge-cyan">SciPy HiGHS Solver</span>
        </div>

        <div className="grid-2" style={{ marginBottom: '1.25rem' }}>
          <div style={{ background: 'var(--bg-surface-elevated)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', padding: '1rem' }}>
            <h3 style={{ fontSize: '0.88rem', color: 'var(--text-primary)', marginBottom: '0.6rem' }}>
              1. Priority-Weighted Objective
            </h3>
            <div className="mono" style={{ background: 'var(--bg-input)', border: '1px solid var(--border-subtle)', padding: '0.7rem 0.85rem', borderRadius: 'var(--radius-sm)', fontSize: '0.82rem', color: 'var(--cyan)' }}>
              maximize  ∑ (W_i · P_i)
              <br />
              W_i = 10·K_i + w_c·C_i + w_f·F_i + w_e·E_i
            </div>
            <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.6rem', lineHeight: '1.45' }}>
              Allocates power P_i weighted by criticality C_i, normalized outage history F_i, and essential load ratio E_i, with a strict tier offset (K_i ∈ {'{0, 1}'}) preventing non-critical loads from outranking critical facilities.
            </p>
          </div>

          <div style={{ background: 'var(--bg-surface-elevated)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', padding: '1rem' }}>
            <h3 style={{ fontSize: '0.88rem', color: 'var(--text-primary)', marginBottom: '0.6rem' }}>
              2. Capacity &amp; Protection Constraints
            </h3>
            <div className="mono" style={{ background: 'var(--bg-input)', border: '1px solid var(--border-subtle)', padding: '0.7rem 0.85rem', borderRadius: 'var(--radius-sm)', fontSize: '0.82rem', color: 'var(--text-primary)' }}>
              ∑ P_i ≤ S  (available substation supply)
              <br />
              0 ≤ P_i ≤ D_i  (feeder demand cap)
              <br />
              P_i ≥ M_i  ∀ i ∈ N_crit  (when S ≥ ∑ M_crit)
            </div>
            <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.6rem', lineHeight: '1.45' }}>
              Guarantees substation bus balance and protects minimum operational power M_i for hospitals and drinking water lift pumps whenever supply permits.
            </p>
          </div>
        </div>

        <div style={{
          background: 'var(--bg-surface-elevated)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-md)',
          padding: '1rem 1.15rem',
        }}>
          <h3 style={{ fontSize: '0.92rem', color: 'var(--text-primary)', marginBottom: '0.85rem' }}>
            Dispatch Testbench
          </h3>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem', flexWrap: 'wrap' }}>
            <div style={{ minWidth: '240px', flex: '0 1 320px' }}>
              <label style={{ display: 'block', fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
                Simulated Generation: <strong className="mono" style={{ color: 'var(--cyan)' }}>{supplyInput.toFixed(1)} MW</strong>
              </label>
              <input
                type="range"
                min="0.0"
                max="28.0"
                step="0.5"
                value={supplyInput}
                onChange={(e) => setSupplyInput(parseFloat(e.target.value))}
              />
            </div>

            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              <button
                className="btn btn-primary btn-sm"
                onClick={() => runSimulation('SCIPY_HIGHS')}
                disabled={running}
              >
                Run Constrained Optimizer
              </button>
              <button
                className="btn btn-outline btn-sm"
                onClick={() => runSimulation('ROTATIONAL_BASELINE')}
                disabled={running}
              >
                Run Rotational Baseline
              </button>
            </div>
          </div>

          {testResult && (
            <div style={{
              background: 'var(--bg-input)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-md)',
              padding: '0.9rem 1rem',
              marginTop: '1rem',
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.65rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                <span className="mono" style={{ fontWeight: 600, fontSize: '0.82rem', color: 'var(--cyan)' }}>
                  {testResult.result_id} • {testResult.algorithm_used}
                </span>
                <span className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                  Solve time: {testResult.solve_time_ms} ms
                </span>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.75rem', fontSize: '0.8rem' }}>
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>Allocated: </span>
                  <strong className="mono" style={{ color: 'var(--emerald)' }}>{testResult.total_allocated_mw} MW</strong>
                </div>
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>Unserved: </span>
                  <strong className="mono" style={{ color: 'var(--rose)' }}>{testResult.unserved_mw} MW</strong>
                </div>
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>Critical Protected: </span>
                  <strong className="mono" style={{ color: 'var(--emerald)' }}>{testResult.critical_protected_count}</strong>
                </div>
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>Fairness Index: </span>
                  <strong className="mono" style={{ color: 'var(--cyan)' }}>{(testResult.fairness_index * 100).toFixed(1)}%</strong>
                </div>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
