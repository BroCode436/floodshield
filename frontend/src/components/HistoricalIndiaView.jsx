import React, { useEffect, useState } from 'react'
import { BarChart3, Search, MapPin, Calendar } from 'lucide-react'
import ProvenanceBadge from './ProvenanceBadge'

export default function HistoricalIndiaView() {
  const [stats, setStats] = useState(null)
  const [districts, setDistricts] = useState([])
  const [search, setSearch] = useState('')
  const [stateFilter, setStateFilter] = useState('')

  useEffect(() => {
    fetch('/api/datasets/summary')
      .then((r) => r.json())
      .then((d) => setStats(d.india_flood_inventory))
  }, [])

  useEffect(() => {
    const params = new URLSearchParams()
    if (search) params.set('search', search)
    if (stateFilter) params.set('state', stateFilter)
    params.set('limit', '35')
    fetch(`/api/ifi/districts?${params.toString()}`)
      .then((r) => r.json())
      .then((d) => setDistricts(d.districts || []))
  }, [search, stateFilter])

  if (!stats) {
    return <div className="p-8 text-center text-sm text-slate-400">Loading India Flood Inventory...</div>
  }

  const maxYearly = Math.max(1, ...(stats.yearly_events || []).map((y) => y.events))

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Recorded Events</span>
            <ProvenanceBadge type="HISTORICAL_RISK" />
          </div>
          <div className="text-2xl font-bold text-white font-mono mt-2">
            {stats.total_events?.toLocaleString()}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            {stats.year_range?.[0]} – {stats.year_range?.[1]} (IFI v3)
          </div>
        </div>

        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Districts Indexed (DFSI)</div>
          <div className="text-2xl font-bold text-amber-400 font-mono mt-2">
            {stats.dfsi_districts_count}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">District Flood Severity Index</div>
        </div>

        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Mean Flood Duration</div>
          <div className="text-2xl font-bold text-cyan-400 font-mono mt-2">
            {stats.mean_duration_days} d
          </div>
          <div className="text-[11px] text-slate-500 mt-1">Across geolocated records</div>
        </div>

        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Recorded Fatalities</div>
          <div className="text-2xl font-bold text-rose-400 font-mono mt-2">
            {stats.total_fatalities_recorded?.toLocaleString()}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">Multi-source IMD + DFO</div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Calendar className="w-4 h-4 text-cyan-400" />
              Annual Flood Events in India (1967–2023)
            </div>
            <span className="text-[11px] text-slate-400">Source: Zenodo 16994648</span>
          </div>
          <div className="h-44 flex items-end gap-[3px] pt-4 border-b border-slate-800">
            {(stats.yearly_events || []).map((y) => (
              <div key={y.year} className="flex-1 flex flex-col items-center group relative h-full justify-end">
                <div
                  style={{ height: `${Math.max(4, (y.events / maxYearly) * 100)}%` }}
                  className="w-full bg-cyan-500/70 hover:bg-cyan-400 rounded-t transition-all"
                  title={`${y.year}: ${y.events} events`}
                />
              </div>
            ))}
          </div>
          <div className="flex justify-between text-[10px] text-slate-500 font-mono mt-1.5">
            <span>{stats.year_range?.[0]}</span>
            <span>1995</span>
            <span>{stats.year_range?.[1]}</span>
          </div>
        </div>

        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-white mb-4">
            <BarChart3 className="w-4 h-4 text-amber-400" />
            Top Flood-Affected States
          </div>
          <div className="space-y-2.5">
            {Object.entries(stats.top_states_by_events || {})
              .slice(0, 7)
              .map(([st, cnt]) => {
                const maxSt = Math.max(...Object.values(stats.top_states_by_events || { a: 1 }))
                return (
                  <div key={st} className="text-xs">
                    <div className="flex justify-between text-slate-300 mb-1">
                      <span>{st}</span>
                      <span className="font-mono text-slate-400">{cnt}</span>
                    </div>
                    <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-amber-400/80 rounded-full"
                        style={{ width: `${(cnt / maxSt) * 100}%` }}
                      />
                    </div>
                  </div>
                )
              })}
          </div>
        </div>
      </div>

      {/* District Flood Severity Index Table */}
      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <MapPin className="w-4 h-4 text-amber-400" />
            District Flood Severity Index (DFSI) & Historical Impact
          </div>
          <div className="flex gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Search district or state..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="bg-slate-950 border border-slate-700 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
              />
            </div>
            <input
              type="text"
              placeholder="Filter state (e.g. BIHAR)"
              value={stateFilter}
              onChange={(e) => setStateFilter(e.target.value)}
              className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500 w-40"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2.5 px-3">District</th>
                <th className="py-2.5 px-3">State</th>
                <th className="py-2.5 px-3">DFSI Score</th>
                <th className="py-2.5 px-3">Flooded Area %</th>
                <th className="py-2.5 px-3">Mean Duration</th>
                <th className="py-2.5 px-3">Fatalities</th>
                <th className="py-2.5 px-3">Population</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {districts.map((d, idx) => (
                <tr key={`${d.district}-${idx}`} className="hover:bg-slate-800/40">
                  <td className="py-2.5 px-3 font-medium text-white">{d.district}</td>
                  <td className="py-2.5 px-3 text-slate-300">{d.state}</td>
                  <td className="py-2.5 px-3 font-mono text-amber-400 font-semibold">{d.dfsi ?? '—'}</td>
                  <td className="py-2.5 px-3 font-mono text-cyan-400">
                    {d.corrected_percent_flooded_area != null ? `${d.corrected_percent_flooded_area}%` : '—'}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-slate-300">
                    {d.mean_flood_duration_days != null ? `${d.mean_flood_duration_days} d` : '—'}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-rose-400">{d.human_fatality ?? '—'}</td>
                  <td className="py-2.5 px-3 font-mono text-slate-400">
                    {d.population != null ? d.population.toLocaleString() : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
