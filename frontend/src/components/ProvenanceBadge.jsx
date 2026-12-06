import React from 'react'

const STYLES = {
  OBSERVED_FLOODING: {
    label: 'Observed Flooding',
    cls: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
  },
  HISTORICAL_RISK: {
    label: 'Historical Risk',
    cls: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  },
  MODEL_ESTIMATE: {
    label: 'Model Estimate',
    cls: 'bg-violet-500/15 text-violet-300 border-violet-500/40',
  },
  USER_REPORT: {
    label: 'User Report',
    cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  },
}

export default function ProvenanceBadge({ type }) {
  const cfg = STYLES[type] || {
    label: type || 'Unknown',
    cls: 'bg-slate-700/40 text-slate-300 border-slate-600',
  }
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border ${cfg.cls}`}
    >
      {cfg.label}
    </span>
  )
}
