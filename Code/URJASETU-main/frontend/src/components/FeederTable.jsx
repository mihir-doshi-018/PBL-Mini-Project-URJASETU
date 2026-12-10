import React, { useState } from 'react';
import { Search } from 'lucide-react';
import { FeederTypeIcon, PriorityBadge, StatusBadge } from './PriorityBadge';

export default function FeederTable({ feeders, allocations, onOverrideClick }) {
  const [searchTerm, setSearchTerm] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');

  const allocationMap = (allocations || []).reduce((acc, item) => {
    acc[item.feeder_id] = item;
    return acc;
  }, {});

  const filteredFeeders = (feeders || []).filter((f) => {
    const matchesSearch =
      f.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      f.feeder_code.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (f.village_name || '').toLowerCase().includes(searchTerm.toLowerCase());

    const matchesType = typeFilter === 'ALL' || f.feeder_type === typeFilter;
    return matchesSearch && matchesType;
  });

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Feeder Allocation Matrix</h2>
          <p className="card-subtitle">
            Per-feeder MW dispatch, protection status, and rule-based decision rationale
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          <div style={{ position: 'relative', minWidth: '210px' }}>
            <Search size={14} style={{ position: 'absolute', left: '10px', top: '10px', color: 'var(--text-muted)' }} />
            <input
              type="text"
              placeholder="Filter feeder or village..."
              className="form-input"
              style={{ paddingLeft: '2rem' }}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>

          <select
            className="form-select"
            style={{ width: 'auto' }}
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
          >
            <option value="ALL">All Feeder Types</option>
            <option value="HOSPITAL_EMERGENCY">Hospitals &amp; Clinics</option>
            <option value="DRINKING_WATER">Drinking Water Lifts</option>
            <option value="DOMESTIC_RURAL">Domestic Rural</option>
            <option value="COMMERCIAL">Commercial / Mills</option>
            <option value="AGRICULTURAL_PUMP">Agricultural Pumps</option>
          </select>
        </div>
      </div>

      <div className="table-wrapper">
        <table className="custom-table">
          <thead>
            <tr>
              <th>Feeder</th>
              <th>Village</th>
              <th>Category</th>
              <th>Demand</th>
              <th>Allocated</th>
              <th>Status</th>
              <th>Priority</th>
              <th>Allocation Rationale</th>
              <th style={{ textAlign: 'right' }}>Override</th>
            </tr>
          </thead>
          <tbody>
            {filteredFeeders.length === 0 ? (
              <tr>
                <td colSpan={9} style={{ textAlign: 'center', padding: '1.75rem', color: 'var(--text-muted)' }}>
                  No feeders match the current filter.
                </td>
              </tr>
            ) : (
              filteredFeeders.map((feeder) => {
                const alloc = allocationMap[feeder.feeder_id];
                const requestedMw = parseFloat(feeder.demand_mw);
                const allocatedMw = alloc ? alloc.allocated_mw : requestedMw;
                const minSupply = parseFloat(feeder.min_supply_mw || 0);
                const pct = requestedMw > 0 ? Math.min(100, (allocatedMw / requestedMw) * 100) : 100;
                const reason = alloc?.decision_reason || 'Nominal dispatch.';

                return (
                  <tr key={feeder.feeder_id}>
                    <td>
                      <div style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{feeder.name}</div>
                      <div className="mono" style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{feeder.feeder_code}</div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 500 }}>{feeder.village_name || feeder.village_id}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{feeder.district || 'Rural Grid'}</div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                        <FeederTypeIcon type={feeder.feeder_type} size={14} />
                        <span>{feeder.feeder_type.replace('_', ' ')}</span>
                      </div>
                    </td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {requestedMw.toFixed(2)} MW
                    </td>
                    <td>
                      <div style={{ minWidth: '95px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', marginBottom: '0.25rem' }}>
                          <span className="mono" style={{ fontWeight: 600, color: allocatedMw > 0 ? 'var(--text-primary)' : 'var(--rose)' }}>
                            {allocatedMw.toFixed(2)} MW
                          </span>
                          <span className="mono" style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{pct.toFixed(0)}%</span>
                        </div>
                        <div style={{ height: '4px', background: 'var(--border-subtle)', borderRadius: '2px', overflow: 'hidden' }}>
                          <div
                            style={{
                              height: '100%',
                              width: `${pct}%`,
                              background: pct >= 95 ? 'var(--emerald)' : pct >= 40 ? 'var(--amber)' : 'var(--rose)',
                            }}
                          />
                        </div>
                      </div>
                    </td>
                    <td>
                      <StatusBadge
                        allocated={allocatedMw}
                        requested={requestedMw}
                        minSupply={minSupply}
                        isCritical={feeder.is_critical}
                        isShed={alloc?.is_shed}
                      />
                    </td>
                    <td>
                      <PriorityBadge
                        score={feeder.priority_score ?? alloc?.priority_score}
                        isCritical={feeder.is_critical}
                      />
                    </td>
                    <td style={{ maxWidth: '290px' }}>
                      <div
                        style={{
                          fontSize: '0.76rem',
                          color: alloc?.is_critical && allocatedMw < minSupply ? 'var(--rose)' : 'var(--text-secondary)',
                          lineHeight: '1.35',
                        }}
                      >
                        {reason}
                      </div>
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <button
                        className="btn btn-outline btn-sm"
                        title="Manual Operator Override"
                        onClick={() => onOverrideClick(feeder, allocatedMw)}
                      >
                        Override
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
