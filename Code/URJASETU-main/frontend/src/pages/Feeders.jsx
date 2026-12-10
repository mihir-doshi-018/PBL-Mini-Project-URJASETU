import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { FeederTypeIcon, PriorityBadge } from '../components/PriorityBadge';
import { Search, MapPin } from 'lucide-react';

export default function Feeders() {
  const [feeders, setFeeders] = useState([]);
  const [villages, setVillages] = useState([]);
  const [districtFilter, setDistrictFilter] = useState('ALL');
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [fData, vData] = await Promise.all([api.getFeeders(), api.getVillages()]);
      setFeeders(fData);
      setVillages(vData);
    } catch (err) {
      console.error('Failed to load feeders:', err);
    }
  };

  const districts = ['ALL', ...new Set(villages.map((v) => v.district).filter(Boolean))];

  const filteredFeeders = feeders.filter((f) => {
    const matchesSearch =
      f.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      f.feeder_code.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (f.village_name || '').toLowerCase().includes(searchTerm.toLowerCase());
    const matchesDistrict = districtFilter === 'ALL' || f.district === districtFilter;
    return matchesSearch && matchesDistrict;
  });

  const totalDemand = feeders.reduce((sum, f) => sum + parseFloat(f.demand_mw || 0), 0);
  const totalPopulation = villages.reduce((sum, v) => sum + (v.population || 0), 0);
  const criticalCount = feeders.filter((f) => f.is_critical).length;

  return (
    <div>
      <section className="card">
        <div className="card-header">
          <div>
            <h1 className="card-title">Feeder &amp; Village Asset Registry</h1>
            <p className="card-subtitle">
              Distribution feeders across {villages.length} villages with criticality ratings and minimum essential thresholds
            </p>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <div style={{ position: 'relative', minWidth: '210px' }}>
              <Search size={14} style={{ position: 'absolute', left: '10px', top: '10px', color: 'var(--text-muted)' }} />
              <input
                type="text"
                placeholder="Search feeder or village..."
                className="form-input"
                style={{ paddingLeft: '2rem' }}
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
            </div>

            <select
              className="form-select"
              style={{ width: 'auto' }}
              value={districtFilter}
              onChange={(e) => setDistrictFilter(e.target.value)}
            >
              {districts.map((d) => (
                <option key={d} value={d}>
                  {d === 'ALL' ? 'All Districts' : d}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="metrics-grid">
          <div className="metric-card">
            <div className="metric-top">
              <span className="metric-label">Total Feeders</span>
            </div>
            <div className="metric-val">{feeders.length}</div>
            <div className="metric-foot">Across {villages.length} habitations</div>
          </div>

          <div className="metric-card">
            <div className="metric-top">
              <span className="metric-label">Critical Feeders</span>
            </div>
            <div className="metric-val" style={{ color: 'var(--rose)' }}>{criticalCount}</div>
            <div className="metric-foot">Hospitals &amp; water treatment</div>
          </div>

          <div className="metric-card">
            <div className="metric-top">
              <span className="metric-label">Peak Demand</span>
            </div>
            <div className="metric-val" style={{ color: 'var(--amber)' }}>
              {totalDemand.toFixed(2)}<span className="metric-unit">MW</span>
            </div>
            <div className="metric-foot">Connected substation load</div>
          </div>

          <div className="metric-card">
            <div className="metric-top">
              <span className="metric-label">Population Served</span>
            </div>
            <div className="metric-val">{totalPopulation.toLocaleString()}</div>
            <div className="metric-foot">Vidarbha rural distribution zone</div>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(310px, 1fr))', gap: '0.85rem' }}>
          {filteredFeeders.map((feeder) => (
            <div
              key={feeder.feeder_id}
              style={{
                background: 'var(--bg-surface-elevated)',
                border: feeder.is_critical ? '1px solid rgba(239, 68, 68, 0.35)' : '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-md)',
                padding: '1rem',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
              }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.55rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <FeederTypeIcon type={feeder.feeder_type} size={15} />
                    <span style={{ fontSize: '0.74rem', color: 'var(--text-secondary)', fontWeight: 500 }}>
                      {feeder.feeder_type.replace('_', ' ')}
                    </span>
                  </div>
                  <PriorityBadge score={feeder.priority_score} isCritical={feeder.is_critical} />
                </div>

                <h3 style={{ fontSize: '0.92rem', fontWeight: 600, marginBottom: '0.15rem', color: 'var(--text-primary)' }}>
                  {feeder.name}
                </h3>
                <div className="mono" style={{ fontSize: '0.73rem', color: 'var(--cyan)', marginBottom: '0.6rem' }}>
                  {feeder.feeder_code}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '0.4rem' }}>
                  <MapPin size={13} color="var(--text-muted)" />
                  <span>{feeder.village_name || feeder.village_id} • {feeder.district || 'Rural'}</span>
                </div>
              </div>

              <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '0.65rem', marginTop: '0.4rem', display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem' }}>
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>Demand: </span>
                  <strong className="mono">{parseFloat(feeder.demand_mw).toFixed(2)} MW</strong>
                </div>
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>Min Safe: </span>
                  <strong className="mono" style={{ color: feeder.min_supply_mw > 0 ? 'var(--cyan)' : 'var(--text-muted)' }}>
                    {parseFloat(feeder.min_supply_mw).toFixed(2)} MW
                  </strong>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
