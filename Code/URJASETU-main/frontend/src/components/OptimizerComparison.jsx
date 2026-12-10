import React from 'react';
import { ArrowRight } from 'lucide-react';

export default function OptimizerComparison({ comparisonData, onApplyRecommended }) {
  if (!comparisonData) return null;

  const { optimized, baseline, comparison_summary } = comparisonData;
  if (!optimized || !baseline) return null;

  const critTotal = (optimized.critical_protected_count || 0) + (optimized.critical_at_risk_count || 0);
  const optCrit = optimized.critical_protected_count || 0;
  const baseCrit = baseline.critical_protected_count || 0;
  const savedCrit = Math.max(0, optCrit - baseCrit);

  const optFairness = (optimized.fairness_index * 100).toFixed(1);
  const baseFairness = (baseline.fairness_index * 100).toFixed(1);
  const fairnessGain = (optimized.fairness_index - baseline.fairness_index) * 100;

  const optGini = (optimized.gini_inequity || 0).toFixed(3);
  const baseGini = (baseline.gini_inequity || 0).toFixed(3);
  const giniDrop = (baseline.gini_inequity || 0) - (optimized.gini_inequity || 0);

  const rows = [
    {
      metric: 'Critical Facilities Protected',
      opt: critTotal > 0 ? `${optCrit} / ${critTotal} (${((optCrit / critTotal) * 100).toFixed(0)}%)` : '0 / 0',
      base: critTotal > 0 ? `${baseCrit} / ${critTotal} (${((baseCrit / critTotal) * 100).toFixed(0)}%)` : '0 / 0',
      delta: savedCrit > 0 ? `+${savedCrit} protected` : 'Equal',
      deltaTone: savedCrit > 0 ? 'badge-emerald' : 'badge-muted',
    },
    {
      metric: 'Village Fairness Index (1 - Gini)',
      opt: `${optFairness}%`,
      base: `${baseFairness}%`,
      delta: `${fairnessGain >= 0 ? '+' : ''}${fairnessGain.toFixed(1)} pts`,
      deltaTone: fairnessGain > 0.05 ? 'badge-emerald' : fairnessGain < -0.05 ? 'badge-amber' : 'badge-muted',
    },
    {
      metric: 'Regional Curtailment Gini',
      opt: optGini,
      base: baseGini,
      delta: `${giniDrop >= 0 ? '-' : '+'}${Math.abs(giniDrop).toFixed(3)}`,
      deltaTone: giniDrop > 0.001 ? 'badge-emerald' : 'badge-muted',
    },
    {
      metric: 'Unserved Energy',
      opt: `${(optimized.unserved_mw ?? 0).toFixed(2)} MW`,
      base: `${(baseline.unserved_mw ?? 0).toFixed(2)} MW`,
      delta: `${optimized.solve_time_ms} ms solve`,
      deltaTone: 'badge-cyan',
    },
  ];

  return (
    <section className="card" style={{ marginBottom: '1.15rem' }}>
      <div className="card-header">
        <div>
          <h2 className="card-title">Schedule Comparison: Constrained Optimizer vs. Rotational Shedding</h2>
          <p className="card-subtitle">
            {comparison_summary?.conclusion ||
              `Evaluated at ${comparisonData.supply_mw?.toFixed(1)} MW supply vs. ${comparisonData.total_demand_mw?.toFixed(1)} MW demand.`}
          </p>
        </div>

        {onApplyRecommended && (
          <button className="btn btn-primary btn-sm" onClick={() => onApplyRecommended(optimized)}>
            Load Optimized Schedule <ArrowRight size={14} />
          </button>
        )}
      </div>

      <div className="table-wrapper">
        <table className="custom-table">
          <thead>
            <tr>
              <th>Evaluation Metric</th>
              <th>UrjaSetu Optimizer ({optimized.algorithm_used})</th>
              <th>Fixed Rotational Baseline</th>
              <th>Delta</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.metric}>
                <td style={{ fontWeight: 500, color: 'var(--text-secondary)' }}>{r.metric}</td>
                <td className="mono" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{r.opt}</td>
                <td className="mono" style={{ color: 'var(--text-secondary)' }}>{r.base}</td>
                <td>
                  <span className={`badge ${r.deltaTone}`}>{r.delta}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
