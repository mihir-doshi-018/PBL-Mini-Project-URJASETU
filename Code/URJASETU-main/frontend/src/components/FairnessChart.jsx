import React, { useState } from 'react';
import { HeartPulse, Droplets } from 'lucide-react';

export default function FairnessChart({ villages, feeders = [], villageBreakdown = [] }) {
  const [sortMode, setSortMode] = useState('BURDEN_DESC');

  // Aggregate real historical outage minutes & events per village from feeders
  const historyByVillage = feeders.reduce((acc, f) => {
    const vid = f.village_id;
    if (!acc[vid]) {
      acc[vid] = { minutes: 0, count: 0 };
    }
    acc[vid].minutes += Number(f.historical_minutes ?? f.total_outage_minutes ?? 0);
    acc[vid].count += Number(f.historical_count ?? f.total_outage_count ?? 0);
    return acc;
  }, {});

  const breakdownByName = (villageBreakdown || []).reduce((acc, item) => {
    acc[item.village_name] = item;
    return acc;
  }, {});

  const villageStats = (villages || []).map((village) => {
    const hist = historyByVillage[village.village_id] || { minutes: 0, count: 0 };
    const current = breakdownByName[village.name];
    return {
      ...village,
      outageMinutes: hist.minutes,
      interruptions: hist.count,
      serviceRatio: current ? current.service_ratio : null,
      allocatedMw: current ? current.allocated_mw : null,
      demandMw: current ? current.demand_mw : null,
    };
  });

  const sortedVillages = [...villageStats].sort((a, b) => {
    if (sortMode === 'BURDEN_DESC') return b.outageMinutes - a.outageMinutes || b.population - a.population;
    if (sortMode === 'SERVICE_ASC') return (a.serviceRatio ?? 1) - (b.serviceRatio ?? 1);
    if (sortMode === 'POP_DESC') return b.population - a.population;
    return a.name.localeCompare(b.name);
  });

  const maxMinutes = Math.max(...villageStats.map((v) => v.outageMinutes), 1);

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Village Equity &amp; Cumulative Outage Burden</h2>
          <p className="card-subtitle">
            Historical outage minutes aggregated from substation logs alongside current-run village service ratios
          </p>
        </div>

        <select
          className="form-select"
          style={{ width: 'auto', fontSize: '0.8rem' }}
          value={sortMode}
          onChange={(e) => setSortMode(e.target.value)}
        >
          <option value="BURDEN_DESC">Highest Outage Burden</option>
          <option value="SERVICE_ASC">Lowest Current Service %</option>
          <option value="POP_DESC">Highest Population</option>
          <option value="NAME_ASC">Village Name (A–Z)</option>
        </select>
      </div>

      <div className="table-wrapper">
        <table className="custom-table">
          <thead>
            <tr>
              <th>Village</th>
              <th>Facilities</th>
              <th>Population</th>
              <th>Outage Events</th>
              <th>Cumulative Outage</th>
              <th>Current Service</th>
            </tr>
          </thead>
          <tbody>
            {sortedVillages.map((v) => {
              const burdenPct = v.outageMinutes > 0 ? Math.min(100, (v.outageMinutes / maxMinutes) * 100) : 0;
              const isHighBurden = v.outageMinutes > 250;
              const svcPct = v.serviceRatio !== null ? v.serviceRatio * 100 : null;

              return (
                <tr key={v.village_id}>
                  <td>
                    <div style={{ fontWeight: 500 }}>{v.name}</div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{v.district}</div>
                  </td>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                      {v.has_primary_health_center === 1 && (
                        <span title="Primary Health Center" style={{ display: 'inline-flex' }}>
                          <HeartPulse size={14} color="var(--rose)" />
                        </span>
                      )}
                      {v.has_water_treatment === 1 && (
                        <span title="Drinking Water Treatment" style={{ display: 'inline-flex' }}>
                          <Droplets size={14} color="var(--cyan)" />
                        </span>
                      )}
                      {v.has_primary_health_center !== 1 && v.has_water_treatment !== 1 && (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>—</span>
                      )}
                    </div>
                  </td>
                  <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                    {v.population?.toLocaleString()}
                  </td>
                  <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                    {v.interruptions}
                  </td>
                  <td style={{ minWidth: '170px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', marginBottom: '0.25rem' }}>
                      <span className="mono" style={{ fontWeight: 600, color: isHighBurden ? 'var(--amber)' : 'var(--text-primary)' }}>
                        {v.outageMinutes} mins
                      </span>
                    </div>
                    <div style={{ height: '4px', background: 'var(--border-subtle)', borderRadius: '2px', overflow: 'hidden' }}>
                      <div
                        style={{
                          height: '100%',
                          width: `${burdenPct}%`,
                          background: isHighBurden ? 'var(--amber)' : 'var(--accent)',
                          transition: 'width 0.25s ease',
                        }}
                      />
                    </div>
                  </td>
                  <td className="mono">
                    {svcPct !== null ? (
                      <span style={{ color: svcPct >= 80 ? 'var(--emerald)' : svcPct >= 40 ? 'var(--amber)' : 'var(--rose)', fontWeight: 600 }}>
                        {svcPct.toFixed(0)}% ({v.allocatedMw?.toFixed(1)}/{v.demandMw?.toFixed(1)} MW)
                      </span>
                    ) : (
                      <span style={{ color: 'var(--text-muted)' }}>—</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
