import React, { useEffect, useState } from 'react'
import { Navigation, CloudRain, AlertTriangle, Shield, Info, ArrowRight } from 'lucide-react'
import ProvenanceBadge from './ProvenanceBadge'

export default function RoadRiskRouter() {
  const [rainfall, setRainfall] = useState(45)
  const [network, setNetwork] = useState(null)
  const [origin, setOrigin] = useState('koramangala')
  const [destination, setDestination] = useState('marathahalli')
  const [routeData, setRouteData] = useState(null)
  const [loading, setLoading] = useState(false)

  const loadNetwork = async (rain) => {
    const r = await fetch(`/api/roads/network?rainfall_mm_hr=${rain}`)
    const data = await r.json()
    setNetwork(data)
  }

  const computeRoute = async (orig, dest, rain) => {
    setLoading(true)
    try {
      const r = await fetch(
        `/api/roads/route?origin=${encodeURIComponent(orig)}&destination=${encodeURIComponent(dest)}&rainfall_mm_hr=${rain}`
      )
      const data = await r.json()
      setRouteData(data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadNetwork(rainfall)
    computeRoute(origin, destination, rainfall)
  }, [rainfall, origin, destination])

  // Project lat/lon onto SVG viewport
  const project = (coords) => {
    if (!network?.nodes?.length) return { x: 0, y: 0 }
    const lats = network.nodes.map((n) => n.lat)
    const lons = network.nodes.map((n) => n.lon)
    const minLat = Math.min(...lats) - 0.015
    const maxLat = Math.max(...lats) + 0.015
    const minLon = Math.min(...lons) - 0.015
    const maxLon = Math.max(...lons) + 0.015
    const [lat, lon] = coords
    const x = ((lon - minLon) / (maxLon - minLon)) * 720 + 40
    const y = (1 - (lat - minLat) / (maxLat - minLat)) * 420 + 30
    return { x, y }
  }

  const riskColor = (status) => {
    if (status === 'HIGH_RISK') return '#f43f5e'
    if (status === 'MODERATE_RISK') return '#f59e0b'
    return '#10b981'
  }

  const fastestIds = new Set(routeData?.fastest_route?.segments?.map((s) => s.id) || [])
  const safestIds = new Set(routeData?.safest_route?.segments?.map((s) => s.id) || [])

  return (
    <div className="space-y-5">
      {/* Epistemic Honesty Banner */}
      <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl px-4 py-3 flex items-start gap-3 text-xs text-amber-200/90">
        <Info className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-amber-300">Data Provenance & Epistemic Notice:</span>{' '}
          Street-level flood risk is a <ProvenanceBadge type="MODEL_ESTIMATE" /> combining terrain elevation, underpass flags, drainage capacity, rainfall intensity, and <ProvenanceBadge type="USER_REPORT" /> signals — it is not claimed as direct street-sensor ground truth unless marked <ProvenanceBadge type="OBSERVED_FLOODING" />.
        </div>
      </div>

      {/* Controls Bar */}
      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
        <div>
          <label className="flex items-center justify-between text-xs font-medium text-slate-300 mb-1.5">
            <span className="flex items-center gap-1.5">
              <CloudRain className="w-3.5 h-3.5 text-cyan-400" />
              Rainfall Intensity
            </span>
            <span className="font-mono text-cyan-400">{rainfall} mm/hr</span>
          </label>
          <input
            type="range"
            min="0"
            max="110"
            step="5"
            value={rainfall}
            onChange={(e) => setRainfall(Number(e.target.value))}
            className="w-full accent-cyan-400"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">Origin</label>
          <select
            value={origin}
            onChange={(e) => setOrigin(e.target.value)}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200"
          >
            {network?.nodes?.map((n) => (
              <option key={n.id} value={n.id}>
                {n.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">Destination</label>
          <select
            value={destination}
            onChange={(e) => setDestination(e.target.value)}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200"
          >
            {network?.nodes?.map((n) => (
              <option key={n.id} value={n.id}>
                {n.name}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-3 gap-2 text-center">
          <div className="bg-rose-500/10 border border-rose-500/30 rounded-lg p-2">
            <div className="text-[10px] text-rose-300">High Risk</div>
            <div className="text-base font-bold text-rose-400 font-mono">
              {network?.summary?.high_risk_segments ?? 0}
            </div>
          </div>
          <div className="bg-amber-500/10 border border-amber-500/30 rounded-lg p-2">
            <div className="text-[10px] text-amber-300">Moderate</div>
            <div className="text-base font-bold text-amber-400 font-mono">
              {network?.summary?.moderate_risk_segments ?? 0}
            </div>
          </div>
          <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-2">
            <div className="text-[10px] text-emerald-300">Low Risk</div>
            <div className="text-base font-bold text-emerald-400 font-mono">
              {network?.summary?.low_risk_segments ?? 0}
            </div>
          </div>
        </div>
      </div>

      {/* Map + Route Comparison */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Interactive Geospatial SVG Network */}
        <div className="lg:col-span-2 bg-slate-900/80 border border-slate-800 rounded-xl p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h3 className="text-sm font-semibold text-white">
              {network?.city || 'Urban Road Network'} — Flood Susceptibility & Safe Routing
            </h3>
            <div className="flex items-center gap-3 text-[11px] text-slate-400">
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-rose-500 inline-block" /> High Risk</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-amber-500 inline-block" /> Moderate</span>
              <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" /> Low</span>
              <span className="flex items-center gap-1"><span className="w-4 h-0.5 bg-cyan-400 inline-block" /> Safest Route</span>
            </div>
          </div>

          <div className="bg-slate-950 rounded-xl border border-slate-800/90 overflow-hidden">
            <svg viewBox="0 0 800 480" className="w-full h-auto">
              {/* Subtle grid */}
              <defs>
                <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
                  <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#1e293b" strokeWidth="0.6" />
                </pattern>
              </defs>
              <rect width="800" height="480" fill="url(#grid)" />

              {/* Road segments */}
              {network?.segments?.map((seg) => {
                const p1 = project(seg.u_coords)
                const p2 = project(seg.v_coords)
                const isSafe = safestIds.has(seg.id)
                const isFast = fastestIds.has(seg.id)
                return (
                  <g key={seg.id}>
                    {isSafe && (
                      <line
                        x1={p1.x}
                        y1={p1.y}
                        x2={p2.x}
                        y2={p2.y}
                        stroke="#22d3ee"
                        strokeWidth="9"
                        strokeOpacity="0.35"
                        strokeLinecap="round"
                      />
                    )}
                    <line
                      x1={p1.x}
                      y1={p1.y}
                      x2={p2.x}
                      y2={p2.y}
                      stroke={riskColor(seg.status)}
                      strokeWidth={isSafe || isFast ? 4 : 2.5}
                      strokeDasharray={isFast && !isSafe ? '6 4' : undefined}
                      strokeLinecap="round"
                    />
                  </g>
                )
              })}

              {/* Junction Nodes */}
              {network?.nodes?.map((n) => {
                const { x, y } = project([n.lat, n.lon])
                const isOrig = n.id === origin
                const isDest = n.id === destination
                return (
                  <g key={n.id} className="cursor-pointer" onClick={() => setDestination(n.id)}>
                    <circle
                      cx={x}
                      cy={y}
                      r={isOrig || isDest ? 8 : 5}
                      fill={isOrig ? '#22d3ee' : isDest ? '#a855f7' : '#0f172a'}
                      stroke={isOrig || isDest ? '#ffffff' : '#64748b'}
                      strokeWidth="2"
                    />
                    <text
                      x={x}
                      y={y - 11}
                      textAnchor="middle"
                      className="fill-slate-300 text-[10px] font-medium select-none"
                    >
                      {n.locality}
                    </text>
                  </g>
                )
              })}
            </svg>
          </div>
        </div>

        {/* Route Comparison Cards */}
        <div className="space-y-4">
          {routeData && !loading && (
            <>
              {/* Safest Route */}
              <div className="bg-slate-900/80 border border-cyan-500/40 rounded-xl p-4">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2 text-cyan-300 font-semibold text-sm">
                    <Shield className="w-4 h-4" />
                    FloodShield Safest Route
                  </div>
                  <span className="text-xs font-mono text-cyan-400">
                    {routeData.safest_route.estimated_time_min} min
                  </span>
                </div>
                <div className="text-xs text-slate-400 mb-3">
                  {routeData.safest_route.total_distance_km} km • Mean Risk:{' '}
                  <span className="text-slate-200 font-mono">
                    {Math.round(routeData.safest_route.mean_segment_risk * 100)}%
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-1 text-[11px] text-slate-300">
                  {routeData.safest_route.node_names.map((name, idx) => (
                    <React.Fragment key={name}>
                      <span className="bg-slate-950 px-2 py-0.5 rounded border border-slate-800">{name.split('/')[0].trim()}</span>
                      {idx < routeData.safest_route.node_names.length - 1 && (
                        <ArrowRight className="w-3 h-3 text-slate-500" />
                      )}
                    </React.Fragment>
                  ))}
                </div>
              </div>

              {/* Fastest Route */}
              <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2 text-slate-200 font-semibold text-sm">
                    <Navigation className="w-4 h-4 text-slate-400" />
                    Standard Fastest Route
                  </div>
                  <span className="text-xs font-mono text-slate-300">
                    {routeData.fastest_route.estimated_time_min} min
                  </span>
                </div>
                <div className="text-xs text-slate-400 mb-3">
                  {routeData.fastest_route.total_distance_km} km • Max Segment Risk:{' '}
                  <span className="text-rose-400 font-mono">
                    {Math.round(routeData.fastest_route.max_segment_risk * 100)}%
                  </span>
                </div>
                {routeData.fastest_route.warnings?.length > 0 ? (
                  <div className="space-y-1.5">
                    {routeData.fastest_route.warnings.map((w, i) => (
                      <div key={i} className="flex items-start gap-1.5 text-[11px] text-rose-300 bg-rose-500/10 border border-rose-500/20 rounded-lg p-2">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        <span>{w}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-xs text-emerald-400">No high-risk flood segments on fastest route.</div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
