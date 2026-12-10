import React, { useState } from 'react';
import { Sliders, Play, CheckCircle, RefreshCw, Scale } from 'lucide-react';

export default function RecommendationPanel({
  onRunOptimization,
  onRunComparison,
  onApproveSchedule,
  currentResult,
  isOptimizing,
  availableSupply,
}) {
  const [criticalityWeight, setCriticalityWeight] = useState(0.50);
  const [fairnessWeight, setFairnessWeight] = useState(0.30);
  const [essentialWeight, setEssentialWeight] = useState(0.20);
  const [strictProtection, setStrictProtection] = useState(true);
  const [operatorName, setOperatorName] = useState('Chief Operator Sharma');
  const [operatorNotes, setOperatorNotes] = useState('');
  const [showApprovalModal, setShowApprovalModal] = useState(false);

  const weightSum = criticalityWeight + fairnessWeight + essentialWeight || 1;
  const normCrit = (criticalityWeight / weightSum) * 100;
  const normFair = (fairnessWeight / weightSum) * 100;
  const normEss = (essentialWeight / weightSum) * 100;

  const handleRun = () => {
    onRunOptimization({
      available_supply_mw: availableSupply,
      criticality_weight: criticalityWeight,
      fairness_weight: fairnessWeight,
      essential_demand_weight: essentialWeight,
      strict_critical_protection: strictProtection,
      algorithm: 'SCIPY_HIGHS',
    });
  };

  const handleCompare = () => {
    onRunComparison({
      available_supply_mw: availableSupply,
      criticality_weight: criticalityWeight,
      fairness_weight: fairnessWeight,
      essential_demand_weight: essentialWeight,
      strict_critical_protection: strictProtection,
    });
  };

  const handleConfirmApproval = () => {
    if (!currentResult?.result_id) return;
    onApproveSchedule(currentResult.result_id, {
      operator_name: operatorName,
      notes: operatorNotes || 'Schedule confirmed and dispatched to substation relays.',
    });
    setShowApprovalModal(false);
  };

  return (
    <>
      <section className="card" style={{ marginBottom: '1.15rem' }}>
        <div className="card-header">
          <div>
            <h2 className="card-title">
              <Sliders size={17} color="var(--cyan)" />
              Dispatch Weights &amp; Schedule Approval
            </h2>
            <p className="card-subtitle">
              Weights normalize automatically (effective split: {normCrit.toFixed(0)}% / {normFair.toFixed(0)}% / {normEss.toFixed(0)}%)
            </p>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <button className="btn btn-outline btn-sm" onClick={handleCompare} disabled={isOptimizing}>
              <Scale size={14} /> Compare Baseline
            </button>
            <button className="btn btn-primary btn-sm" onClick={handleRun} disabled={isOptimizing}>
              {isOptimizing ? <RefreshCw size={14} className="spin" /> : <Play size={14} />}
              {isOptimizing ? 'Running...' : 'Run & Record Schedule'}
            </button>
          </div>
        </div>

        <div className="grid-3" style={{ marginBottom: '1rem' }}>
          <div className="slider-container" style={{ background: 'var(--bg-surface-elevated)', padding: '0.8rem 0.9rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-subtle)' }}>
            <div className="slider-label-row">
              <span>Criticality Weight (w_c)</span>
              <strong className="mono" style={{ color: 'var(--cyan)' }}>{criticalityWeight.toFixed(2)}</strong>
            </div>
            <input
              type="range"
              min="0.1"
              max="1.0"
              step="0.05"
              value={criticalityWeight}
              onChange={(e) => setCriticalityWeight(parseFloat(e.target.value))}
            />
            <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Hospitals, clinics &amp; water plants</div>
          </div>

          <div className="slider-container" style={{ background: 'var(--bg-surface-elevated)', padding: '0.8rem 0.9rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-subtle)' }}>
            <div className="slider-label-row">
              <span>Historical Outage Weight (w_f)</span>
              <strong className="mono" style={{ color: 'var(--cyan)' }}>{fairnessWeight.toFixed(2)}</strong>
            </div>
            <input
              type="range"
              min="0.0"
              max="1.0"
              step="0.05"
              value={fairnessWeight}
              onChange={(e) => setFairnessWeight(parseFloat(e.target.value))}
            />
            <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Prioritizes feeders with past outages</div>
          </div>

          <div className="slider-container" style={{ background: 'var(--bg-surface-elevated)', padding: '0.8rem 0.9rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-subtle)' }}>
            <div className="slider-label-row">
              <span>Essential Ratio Weight (w_e)</span>
              <strong className="mono" style={{ color: 'var(--cyan)' }}>{essentialWeight.toFixed(2)}</strong>
            </div>
            <input
              type="range"
              min="0.0"
              max="1.0"
              step="0.05"
              value={essentialWeight}
              onChange={(e) => setEssentialWeight(parseFloat(e.target.value))}
            />
            <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Minimum supply / demand ratio</div>
          </div>
        </div>

        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.85rem',
          paddingTop: '0.85rem',
          borderTop: '1px solid var(--border-subtle)',
        }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', fontSize: '0.82rem', cursor: 'pointer', color: 'var(--text-secondary)' }}>
            <input
              type="checkbox"
              checked={strictProtection}
              onChange={(e) => setStrictProtection(e.target.checked)}
              style={{ width: '15px', height: '15px', accentColor: 'var(--accent)' }}
            />
            <span>Enforce hard minimum-MW bounds on critical infrastructure</span>
          </label>

          {currentResult && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                Run <span className="mono">{currentResult.result_id}</span>:{' '}
                <strong style={{ color: currentResult.approval_status === 'APPROVED' ? 'var(--emerald)' : 'var(--amber)' }}>
                  {currentResult.approval_status || 'PENDING'}
                </strong>
              </span>

              {currentResult.approval_status !== 'APPROVED' && (
                <button className="btn btn-success btn-sm" onClick={() => setShowApprovalModal(true)}>
                  <CheckCircle size={14} /> Approve &amp; Dispatch
                </button>
              )}
            </div>
          )}
        </div>
      </section>

      {showApprovalModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div style={{ padding: '1.15rem 1.35rem', borderBottom: '1px solid var(--border-subtle)' }}>
              <h3 style={{ fontSize: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <CheckCircle size={18} color="var(--emerald)" /> Confirm Dispatch Schedule
              </h3>
              <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                Run ID: <span className="mono">{currentResult?.result_id}</span>
              </p>
            </div>

            <div style={{ padding: '1.25rem 1.35rem', display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
                  Operator Name / ID
                </label>
                <input
                  type="text"
                  className="form-input"
                  value={operatorName}
                  onChange={(e) => setOperatorName(e.target.value)}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
                  Dispatch Notes
                </label>
                <textarea
                  className="form-input"
                  rows={3}
                  value={operatorNotes}
                  onChange={(e) => setOperatorNotes(e.target.value)}
                  placeholder="Verified critical feeder guarantees and substation bus limits."
                />
              </div>
            </div>

            <div style={{ padding: '0.85rem 1.35rem', background: 'var(--bg-input)', borderTop: '1px solid var(--border-subtle)', display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button className="btn btn-outline btn-sm" onClick={() => setShowApprovalModal(false)}>Cancel</button>
              <button className="btn btn-success btn-sm" onClick={handleConfirmApproval}>Confirm Dispatch</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
