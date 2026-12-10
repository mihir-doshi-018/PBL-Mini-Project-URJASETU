import React from 'react';
import { Shield, Home, Droplets, HeartPulse, Sprout, Building2 } from 'lucide-react';

export function FeederTypeIcon({ type, size = 15 }) {
  switch (type) {
    case 'HOSPITAL_EMERGENCY':
      return <HeartPulse size={size} color="var(--rose)" />;
    case 'DRINKING_WATER':
      return <Droplets size={size} color="var(--cyan)" />;
    case 'AGRICULTURAL_PUMP':
      return <Sprout size={size} color="var(--emerald)" />;
    case 'DOMESTIC_RURAL':
      return <Home size={size} color="var(--amber)" />;
    case 'COMMERCIAL':
    case 'RURAL_ENTERPRISE':
      return <Building2 size={size} color="var(--violet)" />;
    default:
      return <Shield size={size} color="var(--text-secondary)" />;
  }
}

export function PriorityBadge({ score, isCritical }) {
  const normalized = typeof score === 'number' ? score : 0.5;

  if (isCritical) {
    return (
      <span className="badge badge-rose" title={`Critical Infrastructure (Score: ${normalized.toFixed(2)})`}>
        CRIT {normalized.toFixed(2)}
      </span>
    );
  }

  if (normalized >= 0.70) {
    return (
      <span className="badge badge-amber" title={`High Priority (Score: ${normalized.toFixed(2)})`}>
        HIGH {normalized.toFixed(2)}
      </span>
    );
  }

  if (normalized >= 0.45) {
    return (
      <span className="badge badge-cyan" title={`Medium Priority (Score: ${normalized.toFixed(2)})`}>
        MED {normalized.toFixed(2)}
      </span>
    );
  }

  return (
    <span className="badge badge-muted" title={`Standard Priority (Score: ${normalized.toFixed(2)})`}>
      LOW {normalized.toFixed(2)}
    </span>
  );
}

export function StatusBadge({ allocated, requested, minSupply, isCritical, isShed }) {
  if (requested > 0 && allocated >= requested - 0.001) {
    return <span className="badge badge-emerald">ONLINE</span>;
  }
  if (isCritical && minSupply > 0 && allocated >= minSupply - 0.001) {
    return <span className="badge badge-cyan">PROTECTED MIN</span>;
  }
  const computedShed =
    typeof isShed === 'boolean'
      ? isShed
      : minSupply > 0
        ? allocated < minSupply - 0.001
        : requested > 0 && allocated / requested < 0.01;

  if (computedShed) {
    return <span className="badge badge-rose">SHED</span>;
  }
  return <span className="badge badge-amber">CURTAILED</span>;
}
