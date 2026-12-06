import React, { useEffect, useState } from 'react'
import { Database, CheckCircle2, AlertCircle } from 'lucide-react'

export default function DatasetRegistryView() {
  const [summary, setSummary] = useState(null)

  useEffect(() => {
    fetch('/api/datasets/summary')
      .then((r) => r.json())
      .then(setSummary)
  }, [])

  if (!summary) {
    return <div className="p-8 text-center text-sm text-slate-400">Inspecting local datasets...</div>
  }

  const cards = [
    {
      name: 'Dataset A — SenForFlood (CEMS Subset)',
      available: summary.senforflood?.available_locally,
      source: summary.senforflood?.source,
      stats: [
        ['Paired Multi-Layer Samples', summary.senforflood?.paired_samples_count],
        ['Image Resolution', summary.senforflood?.image_dimensions],
        ['Event Split Policy', summary.senforflood?.event_split_policy],
        ['Mean Flood Pixel %', `${((summary.senforflood?.mean_flood_pixel_fraction || 0) * 100).toFixed(2)}%`],
        ['Mean Perm Water %', `${((summary.senforflood?.mean_permanent_water_fraction || 0) * 100).toFixed(2)}%`],
      ],
    },
    {
      name: 'Dataset B — India Flood Inventory (IFI-Impacts v3)',
      available: summary.india_flood_inventory?.total_events > 0,
      source: summary.india_flood_inventory?.source,
      stats: [
        ['Total Historical Events', summary.india_flood_inventory?.total_events?.toLocaleString()],
        ['Year Range', (summary.india_flood_inventory?.year_range || []).join(' – ')],
        ['Districts with DFSI', summary.india_flood_inventory?.dfsi_districts_count],
        ['Geolocated Events', summary.india_flood_inventory?.geolocated_events?.toLocaleString()],
      ],
    },
    {
      name: 'Dataset C — STURM-Flood (Zenodo 12748983)',
      available: summary.sturm_flood?.available_locally,
      source: summary.sturm_flood?.zenodo_record,
      stats: [
        ['Expected Format', summary.sturm_flood?.expected_format],
        ['Local GeoTIFF Count', summary.sturm_flood?.extracted_tif_count ?? summary.sturm_flood?.tif_count ?? 0],
        ['Status Note', summary.sturm_flood?.reason || 'Ready'],
      ],
    },
    {
      name: 'Dataset D — UrbanSARFloods (CVPRW 2024)',
      available: summary.urbansarfloods?.available_locally,
      source: summary.urbansarfloods?.source,
      stats: [
        ['Local 256×256 SAR Chips', summary.urbansarfloods?.tif_count],
        ['Events Present', (summary.urbansarfloods?.events || []).join(', ') || 'None'],
        ['Chip Shape', summary.urbansarfloods?.sample_shape || '—'],
      ],
    },
  ]

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
      {cards.map((c) => (
        <div key={c.name} className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-cyan-400 shrink-0" />
              <h3 className="text-sm font-semibold text-white">{c.name}</h3>
            </div>
            {c.available ? (
              <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300 bg-emerald-500/15 border border-emerald-500/30 px-2 py-0.5 rounded-full">
                <CheckCircle2 className="w-3 h-3" /> Active
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-[11px] text-amber-300 bg-amber-500/15 border border-amber-500/30 px-2 py-0.5 rounded-full">
                <AlertCircle className="w-3 h-3" /> Local Adapter Ready
              </span>
            )}
          </div>
          <div className="text-[11px] text-slate-400 break-all">{c.source}</div>
          <div className="divide-y divide-slate-800/80 border-t border-slate-800/80 pt-2">
            {c.stats.map(([k, v]) => (
              <div key={k} className="py-2 flex justify-between gap-4 text-xs">
                <span className="text-slate-400">{k}</span>
                <span className="text-slate-200 font-mono text-right">{v ?? '—'}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
