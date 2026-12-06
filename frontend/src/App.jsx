import React, { useEffect, useState } from 'react'
import { ShieldAlert, Navigation, Satellite, BarChart3, Siren, Database } from 'lucide-react'
import RoadRiskRouter from './components/RoadRiskRouter'
import SatelliteLab from './components/SatelliteLab'
import HistoricalIndiaView from './components/HistoricalIndiaView'
import EmergencyReportsView from './components/EmergencyReportsView'
import DatasetRegistryView from './components/DatasetRegistryView'

const TABS = [
  { id: 'routing', label: 'Road Risk & Safe Routing', icon: Navigation },
  { id: 'satellite', label: 'AI Flood Detection', icon: Satellite },
  { id: 'india', label: 'India Flood Inventory', icon: BarChart3 },
  { id: 'emergency', label: 'Emergency & Reports', icon: Siren },
  { id: 'datasets', label: 'Dataset Pipeline', icon: Database },
]

export default function App() {
  const [tab, setTab] = useState('routing')
  const [health, setHealth] = useState(null)

  useEffect(() => {
    fetch('/api/health')
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => {})
  }, [])

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-800/90 bg-slate-950/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/20">
              <ShieldAlert className="w-5 h-5 text-slate-950" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white flex items-center gap-2">
                FloodShield AI
                <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  v1.0
                </span>
              </h1>
              <p className="text-[11px] text-slate-400">
                Multi-Source Flood Intelligence • Satellite Segmentation • Safe Urban Routing
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 text-xs">
            {health && (
              <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg font-mono text-[11px]">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                <span className="text-slate-300">
                  {health.device?.toUpperCase()} • {health.weights_loaded ? 'U-Net Ready' : 'Untrained'}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex gap-1 overflow-x-auto">
          {TABS.map((t) => {
            const Icon = t.icon
            const active = tab === t.id
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`flex items-center gap-2 px-4 py-2.5 text-xs font-medium border-b-2 transition whitespace-nowrap cursor-pointer ${
                  active
                    ? 'border-cyan-400 text-cyan-300 bg-cyan-500/5'
                    : 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-900/50'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            )
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {tab === 'routing' && <RoadRiskRouter />}
        {tab === 'satellite' && <SatelliteLab />}
        {tab === 'india' && <HistoricalIndiaView />}
        {tab === 'emergency' && <EmergencyReportsView />}
        {tab === 'datasets' && <DatasetRegistryView />}
      </main>
    </div>
  )
}
