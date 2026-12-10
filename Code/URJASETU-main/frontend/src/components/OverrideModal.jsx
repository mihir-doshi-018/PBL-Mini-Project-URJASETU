import React, { useState } from 'react';
import { ShieldAlert, Check } from 'lucide-react';

export default function OverrideModal({ feeder, currentAllocated, onClose, onConfirm }) {
  const [overrideMw, setOverrideMw] = useState(currentAllocated || 0);
  const [reason, setReason] = useState('Emergency feeder switching / substation contingency');
  const [operatorName, setOperatorName] = useState('Chief Operator Sharma');

  if (!feeder) return null;

  const maxDemand = parseFloat(feeder.demand_mw || 2.0);
  const minSupply = parseFloat(feeder.min_supply_mw || 0.0);

  const handleSubmit = (e) => {
    e.preventDefault();
    onConfirm({
      feeder_id: feeder.feeder_id,
      override_mw: parseFloat(overrideMw),
      operator_name: operatorName,
      reason: reason,
    });
  };

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <form onSubmit={handleSubmit}>
          <div style={{ padding: '1.15rem 1.35rem', borderBottom: '1px solid var(--border-subtle)' }}>
            <h3 style={{ fontSize: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <ShieldAlert size={18} color="var(--amber)" /> Manual Feeder Override
            </h3>
            <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
              {feeder.name} (<span className="mono">{feeder.feeder_code}</span>) • Min: <span className="mono">{minSupply.toFixed(2)} MW</span>
            </p>
          </div>

          <div style={{ padding: '1.25rem 1.35rem', display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
            <div style={{
              background: 'var(--amber-muted)',
              border: '1px solid rgba(245, 158, 11, 0.25)',
              padding: '0.65rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              fontSize: '0.78rem',
              color: 'var(--text-secondary)',
            }}>
              Manual overrides are validated against substation capacity and recorded in the audit log.
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
                <span>Allocation Setpoint (MW)</span>
                <span className="mono" style={{ color: 'var(--cyan)' }}>{Number(overrideMw).toFixed(2)} / {maxDemand.toFixed(2)} MW</span>
              </div>
              <input
                type="range"
                min="0"
                max={maxDemand}
                step="0.05"
                value={overrideMw}
                onChange={(e) => setOverrideMw(parseFloat(e.target.value))}
              />
              <input
                type="number"
                step="0.05"
                min="0"
                max={maxDemand}
                className="form-input"
                style={{ marginTop: '0.5rem' }}
                value={overrideMw}
                onChange={(e) => setOverrideMw(parseFloat(e.target.value) || 0)}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
                Justification / Reason
              </label>
              <textarea
                className="form-input"
                rows={2}
                required
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="State emergency load, pump maintenance, or switching contingency..."
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>
                Authorizing Operator
              </label>
              <input
                type="text"
                className="form-input"
                required
                value={operatorName}
                onChange={(e) => setOperatorName(e.target.value)}
              />
            </div>
          </div>

          <div style={{ padding: '0.85rem 1.35rem', background: 'var(--bg-input)', borderTop: '1px solid var(--border-subtle)', display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
            <button type="button" className="btn btn-outline btn-sm" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary btn-sm">
              <Check size={14} /> Apply Override
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
