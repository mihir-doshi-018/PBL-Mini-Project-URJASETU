import React from 'react';
import { Zap, AlertTriangle } from 'lucide-react';

export default function SupplyOverview({
  supplyData,
  talukas = [],
  selectedTaluka = 'ALL',
  onTalukaChange,
  feederCount = 0,
  villageCount = 0,
  onScenarioChange,
  onSupplyChange,
  isRunning,
}) {
  if (!supplyData) return null;

  const totalDemand = supplyData.total_demand_mw || 25.2;
  const availableSupply = supplyData.available_supply_mw ?? 15.0;
  const shortage = Math.max(0, totalDemand - availableSupply);
  const supplyRatio = totalDemand > 0 ? Math.min(100, (availableSupply / totalDemand) * 100) : 100;
  const sliderMax = Math.max(10, Math.ceil(totalDemand * 1.15));
  const sliderStep = totalDemand > 200 ? 5 : totalDemand > 40 ? 1 : 0.5;

  const getStatusBadge = () => {
    if (shortage <= 0.01) {
      return <span className="badge badge-emerald"><span className="status-dot"></span> BALANCED</span>;
    } else if (availableSupply >= totalDemand * 0.7) {
      return <span className="badge badge-amber"><AlertTriangle size={12} /> MODERATE DEFICIT</span>;
    } else if (availableSupply >= totalDemand * 0.45) {
      return <span className="badge badge-rose"><AlertTriangle size={12} /> SEVERE DROUGHT</span>;
    } else {
      return <span className="badge badge-rose"><Zap size={12} /> CRITICAL DEFICIT</span>;
    }
  };

  const handleSliderChange = (e) => {
    onSupplyChange(parseFloat(e.target.value));
  };

  const barColor =
    supplyRatio >= 100 ? 'var(--emerald)' : supplyRatio >= 60 ? 'var(--amber)' : 'var(--rose)';

  return (
    <section className="card" style={{ marginBottom: '1.15rem' }}>
      <div className="card-header">
        <div>
          <h2 className="card-title">Substation Supply &amp; Load Balance</h2>
          <p className="card-subtitle">
            Incoming generation capacity vs. aggregated rural feeder demand
          </p>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
          {talukas.length > 0 && onTalukaChange && (
            <select
              className="form-select"
              style={{ width: 'auto', fontSize: '0.8rem' }}
              value={selectedTaluka}
              onChange={(e) => onTalukaChange(e.target.value)}
              aria-label="Select Taluka Zone"
            >
              <option value="ALL">All Sangli Talukas</option>
              {talukas.map((t) => (
                <option key={t.taluka} value={t.taluka}>
                  {t.taluka} ({t.village_count} villages)
                </option>
              ))}
            </select>
          )}
          {getStatusBadge()}
        </div>
      </div>

      {/* Telemetry Strip */}
      <div className="metrics-grid">
        <div className="metric-card">
          <div className="metric-top">
            <span className="metric-label">Aggregated Demand</span>
          </div>
          <div className="metric-val">
            {totalDemand.toFixed(2)}<span className="metric-unit">MW</span>
          </div>
          <div className="metric-foot">{feederCount} feeders across {villageCount} villages</div>
        </div>

        <div className="metric-card">
          <div className="metric-top">
            <span className="metric-label">Available Generation</span>
          </div>
          <div className="metric-val" style={{ color: 'var(--cyan)' }}>
            {availableSupply.toFixed(2)}<span className="metric-unit">MW</span>
          </div>
          <div className="metric-foot">{supplyRatio.toFixed(1)}% of total request</div>
        </div>

        <div className="metric-card">
          <div className="metric-top">
            <span className="metric-label">Active Deficit</span>
          </div>
          <div className="metric-val" style={{ color: shortage > 0 ? 'var(--rose)' : 'var(--emerald)' }}>
            {shortage.toFixed(2)}<span className="metric-unit">MW</span>
          </div>
          <div className="metric-foot">
            {shortage > 0 ? 'Load shedding required' : 'No curtailment required'}
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-top">
            <span className="metric-label">Grid Telemetry</span>
          </div>
          <div className="metric-val">
            {(supplyData.grid_frequency_hz || 49.85).toFixed(2)}<span className="metric-unit">Hz</span>
          </div>
          <div className="metric-foot">
            Drought index: <span className="mono">{(supplyData.drought_index ?? 0.65).toFixed(2)}</span>
          </div>
        </div>
      </div>

      {/* Capacity Meter */}
      <div style={{ marginBottom: '1.1rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', marginBottom: '0.35rem', color: 'var(--text-secondary)' }}>
          <span>Available Capacity / Total Demand</span>
          <span className="mono">{availableSupply.toFixed(2)} / {totalDemand.toFixed(2)} MW ({supplyRatio.toFixed(1)}%)</span>
        </div>
        <div style={{ width: '100%', height: '6px', background: 'var(--border-subtle)', borderRadius: '3px', overflow: 'hidden' }}>
          <div
            style={{
              height: '100%',
              width: `${supplyRatio}%`,
              background: barColor,
              transition: 'width 0.25s ease',
            }}
          />
        </div>
      </div>

      {/* Scenario Presets & What-If Slider */}
      <div style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: '1rem',
        paddingTop: '0.9rem',
        borderTop: '1px solid var(--border-subtle)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)', fontWeight: 600, letterSpacing: '0.04em', marginRight: '0.25rem' }}>
            SCENARIOS
          </span>
          <button className="btn btn-outline btn-sm" onClick={() => onSupplyChange(Math.round(totalDemand * 1.05 * 10) / 10)} disabled={isRunning}>
            Normal (105%)
          </button>
          <button className="btn btn-outline btn-sm" onClick={() => onSupplyChange(Math.round(totalDemand * 0.75 * 10) / 10)} disabled={isRunning}>
            Moderate (75%)
          </button>
          <button
            className="btn btn-outline btn-sm"
            style={{ borderColor: 'rgba(245, 158, 11, 0.4)', color: 'var(--amber)' }}
            onClick={() => onSupplyChange(Math.round(totalDemand * 0.55 * 10) / 10)}
            disabled={isRunning}
          >
            Severe Drought (55%)
          </button>
          <button
            className="btn btn-outline btn-sm"
            style={{ borderColor: 'rgba(239, 68, 68, 0.4)', color: 'var(--rose)' }}
            onClick={() => onSupplyChange(Math.round(totalDemand * 0.30 * 10) / 10)}
            disabled={isRunning}
          >
            Extreme Crisis (30%)
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', minWidth: '280px' }}>
          <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
            What-if Supply: <strong className="mono" style={{ color: 'var(--cyan)' }}>{availableSupply.toFixed(1)} MW</strong>
          </span>
          <input
            type="range"
            min="0.0"
            max={sliderMax}
            step={sliderStep}
            value={Math.min(sliderMax, availableSupply)}
            onChange={handleSliderChange}
            aria-label="Adjust Available Supply"
          />
        </div>
      </div>
    </section>
  );
}
