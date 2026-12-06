import React, { useEffect, useState } from 'react'
import { Siren, MessageSquarePlus, ThumbsUp, Send } from 'lucide-react'
import ProvenanceBadge from './ProvenanceBadge'

export default function EmergencyReportsView() {
  const [reports, setReports] = useState([])
  const [priorities, setPriorities] = useState([])
  const [segments, setSegments] = useState([])
  const [rainfall, setRainfall] = useState(45)

  const [form, setForm] = useState({
    segment_id: 'seg_hsr_bel',
    water_depth_cm: 30,
    severity: 'moderate',
    description: '',
    reporter_type: 'Citizen',
  })
  const [submitting, setSubmitting] = useState(false)

  const refresh = async (rain = rainfall) => {
    const [rRep, rPri, rNet] = await Promise.all([
      fetch('/api/reports').then((r) => r.json()),
      fetch(`/api/emergency/priorities?rainfall_mm_hr=${rain}`).then((r) => r.json()),
      fetch(`/api/roads/network?rainfall_mm_hr=${rain}`).then((r) => r.json()),
    ])
    setReports(rRep.reports || [])
    setPriorities(rPri.priorities || [])
    setSegments(rNet.segments || [])
  }

  useEffect(() => {
    refresh(rainfall)
  }, [rainfall])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!form.description.trim()) return
    setSubmitting(true)
    const seg = segments.find((s) => s.id === form.segment_id)
    try {
      await fetch('/api/reports', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          locality: seg ? seg.v_name.split('/')[0].trim() : 'Bengaluru',
          segment_id: form.segment_id,
          road_name: seg ? seg.name : form.segment_id,
          water_depth_cm: Number(form.water_depth_cm),
          severity: form.severity,
          description: form.description,
          reporter_type: form.reporter_type,
        }),
      })
      setForm({ ...form, description: '' })
      await refresh()
    } finally {
      setSubmitting(false)
    }
  }

  const handleUpvote = async (id) => {
    await fetch(`/api/reports/${id}/upvote`, { method: 'POST' })
    await refresh()
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* Emergency Priority Queue */}
      <div className="lg:col-span-2 space-y-4">
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div className="flex items-center gap-2">
              <div className="p-2 rounded-lg bg-rose-500/15 text-rose-400">
                <Siren className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-white">Emergency Dispatch Priority Queue</h2>
                <p className="text-xs text-slate-400">
                  Ranked by composite flood risk, hospital/underpass criticality, population exposure & report corroboration
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-400">Rainfall:</span>
              <input
                type="range"
                min="0"
                max="110"
                step="5"
                value={rainfall}
                onChange={(e) => setRainfall(Number(e.target.value))}
                className="w-24 accent-cyan-400"
              />
              <span className="font-mono text-cyan-400">{rainfall} mm/h</span>
            </div>
          </div>

          <div className="space-y-3">
            {priorities.map((p) => (
              <div
                key={p.segment_id}
                className="bg-slate-950/80 border border-slate-800 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold font-mono ${
                        p.priority_tier === 'P1_CRITICAL'
                          ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40'
                          : p.priority_tier === 'P2_HIGH'
                          ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
                          : 'bg-slate-800 text-slate-300'
                      }`}
                    >
                      {p.priority_tier}
                    </span>
                    <span className="font-semibold text-sm text-white">{p.road_name}</span>
                    <ProvenanceBadge type={p.provenance} />
                  </div>
                  <div className="text-xs text-slate-400 mt-1.5">
                    Action: <span className="text-cyan-300">{p.recommended_action}</span> • Reports:{' '}
                    <span className="text-slate-200 font-mono">{p.corroborating_reports}</span> ({p.total_upvotes} upvotes)
                    {p.max_reported_depth_cm > 0 && ` • Max depth: ${p.max_reported_depth_cm} cm`}
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-[10px] uppercase text-slate-500">Urgency</div>
                  <div className="text-2xl font-bold font-mono text-rose-400">{p.urgency_score}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Live Crowdsourced Feed */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-white mb-3">Recent Crowdsourced Street Reports</h3>
          <div className="space-y-3">
            {reports.map((r) => (
              <div key={r.id} className="bg-slate-950/70 border border-slate-800/80 rounded-xl p-3.5 flex items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-white">{r.road_name}</span>
                    <ProvenanceBadge type={r.provenance} />
                    <span className="text-[11px] font-mono text-amber-300">{r.water_depth_cm} cm</span>
                    <span className="text-[11px] text-slate-500 uppercase">{r.severity}</span>
                  </div>
                  <p className="text-xs text-slate-300 mt-1">{r.description}</p>
                  <div className="text-[10px] text-slate-500 mt-1">
                    {r.reporter_type} • {r.timestamp}
                  </div>
                </div>
                <button
                  onClick={() => handleUpvote(r.id)}
                  className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-300 shrink-0 transition"
                >
                  <ThumbsUp className="w-3.5 h-3.5 text-emerald-400" />
                  <span className="font-mono">{r.upvotes}</span>
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Submit Report Form */}
      <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 h-fit">
        <div className="flex items-center gap-2 text-sm font-semibold text-white mb-4">
          <MessageSquarePlus className="w-4 h-4 text-emerald-400" />
          Report Waterlogging / Flooded Road
        </div>
        <form onSubmit={handleSubmit} className="space-y-3.5 text-xs">
          <div>
            <label className="block text-slate-400 mb-1">Road Corridor</label>
            <select
              value={form.segment_id}
              onChange={(e) => setForm({ ...form, segment_id: e.target.value })}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-200"
            >
              {segments.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-400 mb-1">Water Depth (cm)</label>
              <input
                type="number"
                min="1"
                max="300"
                value={form.water_depth_cm}
                onChange={(e) => setForm({ ...form, water_depth_cm: e.target.value })}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-200"
              />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Severity</label>
              <select
                value={form.severity}
                onChange={(e) => setForm({ ...form, severity: e.target.value })}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-200"
              >
                <option value="low">Low (Ankle)</option>
                <option value="moderate">Moderate (Wheel)</option>
                <option value="severe">Severe (Knee+)</option>
                <option value="impassable">Impassable</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Observation Details</label>
            <textarea
              rows="3"
              required
              placeholder="Describe blocked lanes, underpass depth, or stalled vehicles..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-200"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full flex items-center justify-center gap-2 bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold py-2.5 rounded-lg transition cursor-pointer"
          >
            <Send className="w-3.5 h-3.5" />
            {submitting ? 'Submitting...' : 'Submit Citizen Report'}
          </button>
        </form>
      </div>
    </div>
  )
}
