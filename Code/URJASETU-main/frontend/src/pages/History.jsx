import React, { useState, useEffect } from 'react';
import { api } from '../services/api';

export default function History() {
  const [activeTab, setActiveTab] = useState('ALLOCATIONS');
  const [allocations, setAllocations] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [outages, setOutages] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadHistory();
  }, [activeTab]);

  const loadHistory = async () => {
    try {
      setLoading(true);
      if (activeTab === 'ALLOCATIONS') {
        const data = await api.getAllocationsHistory(30);
        setAllocations(data);
      } else if (activeTab === 'AUDIT') {
        const data = await api.getAuditTrail(50);
        setAuditLogs(data);
      } else if (activeTab === 'OUTAGES') {
        const data = await api.getOutages(50);
        setOutages(data);
      }
    } catch (err) {
      console.error('Failed to load history:', err);
    } finally {
      setLoading(false);
    }
  };

  const getAuditBadgeClass = (action) => {
    if (action === 'APPROVED') return 'badge-emerald';
    if (action === 'OVERRIDDEN') return 'badge-amber';
    if (action === 'REJECTED') return 'badge-rose';
    return 'badge-cyan';
  };

  return (
    <div>
      <section className="card">
        <div className="card-header">
          <div>
            <h1 className="card-title">Audit Trail &amp; Outage Ledger</h1>
            <p className="card-subtitle">
              Recorded dispatch runs, operator approvals, manual overrides, and feeder outage events
            </p>
          </div>

          <div style={{ display: 'flex', gap: '0.35rem', background: 'var(--bg-input)', padding: '0.25rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-subtle)' }}>
            <button
              className={`btn btn-sm ${activeTab === 'ALLOCATIONS' ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setActiveTab('ALLOCATIONS')}
            >
              Dispatch Runs
            </button>
            <button
              className={`btn btn-sm ${activeTab === 'AUDIT' ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setActiveTab('AUDIT')}
            >
              Audit Log
            </button>
            <button
              className={`btn btn-sm ${activeTab === 'OUTAGES' ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setActiveTab('OUTAGES')}
            >
              Outage Events
            </button>
          </div>
        </div>

        {activeTab === 'ALLOCATIONS' && (
          <div className="table-wrapper">
            <table className="custom-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Timestamp</th>
                  <th>Supply / Demand</th>
                  <th>Deficit</th>
                  <th>Critical Protected</th>
                  <th>Fairness Index</th>
                  <th>Status</th>
                  <th>Solver</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={8} style={{ textAlign: 'center', padding: '1.75rem', color: 'var(--text-muted)' }}>
                      Loading dispatch history...
                    </td>
                  </tr>
                ) : allocations.length === 0 ? (
                  <tr>
                    <td colSpan={8} style={{ textAlign: 'center', padding: '1.75rem', color: 'var(--text-muted)' }}>
                      No optimization runs recorded yet.
                    </td>
                  </tr>
                ) : (
                  allocations.map((a) => (
                    <tr key={a.result_id}>
                      <td className="mono" style={{ color: 'var(--cyan)', fontWeight: 500 }}>{a.result_id}</td>
                      <td className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>{a.timestamp}</td>
                      <td className="mono">
                        {a.available_supply_mw?.toFixed(1)} / {a.total_demand_mw?.toFixed(1)} MW
                      </td>
                      <td className="mono" style={{ color: a.shortage_mw > 0 ? 'var(--rose)' : 'var(--emerald)' }}>
                        {a.shortage_mw?.toFixed(1)} MW
                      </td>
                      <td className="mono" style={{ color: 'var(--emerald)' }}>
                        {a.critical_protected_count}
                      </td>
                      <td className="mono" style={{ color: 'var(--cyan)' }}>
                        {((a.fairness_index || 0) * 100).toFixed(1)}%
                      </td>
                      <td>
                        <span className={`badge ${a.approval_status === 'APPROVED' ? 'badge-emerald' : a.approval_status === 'OVERRIDDEN' ? 'badge-amber' : 'badge-muted'}`}>
                          {a.approval_status || 'PENDING'}
                        </span>
                      </td>
                      <td className="mono" style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                        {a.algorithm_used || 'SCIPY_HIGHS_LP'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {activeTab === 'AUDIT' && (
          <div className="table-wrapper">
            <table className="custom-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Timestamp</th>
                  <th>Run ID</th>
                  <th>Action</th>
                  <th>Operator</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', padding: '1.75rem', color: 'var(--text-muted)' }}>
                      Loading audit logs...
                    </td>
                  </tr>
                ) : auditLogs.length === 0 ? (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', padding: '1.75rem', color: 'var(--text-muted)' }}>
                      No audit entries recorded yet.
                    </td>
                  </tr>
                ) : (
                  auditLogs.map((log) => (
                    <tr key={log.log_id}>
                      <td className="mono" style={{ color: 'var(--text-muted)' }}>#{log.log_id}</td>
                      <td className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>{log.timestamp}</td>
                      <td className="mono" style={{ fontSize: '0.76rem', color: 'var(--cyan)' }}>{log.result_id || '—'}</td>
                      <td>
                        <span className={`badge ${getAuditBadgeClass(log.action)}`}>{log.action}</span>
                      </td>
                      <td style={{ fontWeight: 500 }}>{log.operator_name}</td>
                      <td style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{log.details}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {activeTab === 'OUTAGES' && (
          <div className="table-wrapper">
            <table className="custom-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Feeder</th>
                  <th>Village</th>
                  <th>Start Time</th>
                  <th>Duration</th>
                  <th>Reason</th>
                  <th>Interruptions</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={7} style={{ textAlign: 'center', padding: '1.75rem', color: 'var(--text-muted)' }}>
                      Loading outage records...
                    </td>
                  </tr>
                ) : outages.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ textAlign: 'center', padding: '1.75rem', color: 'var(--text-muted)' }}>
                      No outage events recorded.
                    </td>
                  </tr>
                ) : (
                  outages.map((o) => (
                    <tr key={o.outage_id}>
                      <td className="mono" style={{ color: 'var(--text-muted)' }}>#{o.outage_id}</td>
                      <td className="mono" style={{ color: 'var(--cyan)' }}>{o.feeder_id}</td>
                      <td style={{ color: 'var(--text-secondary)' }}>{o.village_name || '—'}</td>
                      <td className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>{o.start_time}</td>
                      <td className="mono" style={{ fontWeight: 600, color: o.duration_minutes > 120 ? 'var(--rose)' : 'var(--amber)' }}>
                        {o.duration_minutes} mins
                      </td>
                      <td>
                        <span className="badge badge-muted">{o.reason}</span>
                      </td>
                      <td className="mono">{o.interruption_count}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
