import React, { useEffect, useState } from 'react'
import { Upload, Satellite, ShieldCheck, AlertCircle, Layers, Cpu } from 'lucide-react'
import ProvenanceBadge from './ProvenanceBadge'

export default function SatelliteLab() {
  const [samples, setSamples] = useState({ senforflood_samples: [], urbansarfloods_files: [], training_metrics: {} })
  const [selectedSample, setSelectedSample] = useState('')
  const [selectedUrban, setSelectedUrban] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    fetch('/api/ml/samples')
      .then((r) => r.json())
      .then((data) => {
        setSamples(data)
        const testFirst =
          data.senforflood_samples?.find((s) => s.split === 'held_out_test') ||
          data.senforflood_samples?.[0]
        if (testFirst) {
          setSelectedSample(testFirst.sample_id)
          runSenForFlood(testFirst.sample_id)
        }
      })
      .catch(() => setError('Failed to load satellite sample list.'))
  }, [])

  const runSenForFlood = async (id) => {
    if (!id) return
    setLoading(true)
    setError('')
    try {
      const r = await fetch(`/api/ml/predict/sample/${encodeURIComponent(id)}`, { method: 'POST' })
      const data = await r.json()
      if (!r.ok) throw new Error(data.detail || 'Inference failed')
      setResult(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const runUrbanSar = async (relPath) => {
    if (!relPath) return
    setLoading(true)
    setError('')
    try {
      const r = await fetch(`/api/ml/predict/urbansar?rel_path=${encodeURIComponent(relPath)}`, {
        method: 'POST',
      })
      const data = await r.json()
      if (!r.ok) throw new Error(data.detail || 'Inference failed')
      setResult(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const handleUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const form = new FormData()
      form.append('file', file)
      const r = await fetch('/api/ml/predict/upload', { method: 'POST', body: form })
      const data = await r.json()
      if (!r.ok) throw new Error(data.detail || 'Upload inference failed')
      setResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const tm = samples.training_metrics || {}

  return (
    <div className="space-y-6">
      {/* Model Header & Controls */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-slate-900/80 border border-slate-800 rounded-xl p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-cyan-500/15 text-cyan-400">
                <Satellite className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-white">AI Satellite Flood Segmentation</h2>
                <p className="text-xs text-slate-400">
                  ResNet-34 U-Net (6-ch Sentinel-2 + Sentinel-1 SAR) with 4-way TTA uncertainty
                </p>
              </div>
            </div>
            {result && <ProvenanceBadge type={result.provenance} />}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">
                SenForFlood CEMS Sample (Event-Split)
              </label>
              <div className="flex gap-2">
                <select
                  value={selectedSample}
                  onChange={(e) => {
                    setSelectedSample(e.target.value)
                    runSenForFlood(e.target.value)
                  }}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
                >
                  {samples.senforflood_samples?.map((s) => (
                    <option key={s.sample_id} value={s.sample_id}>
                      {s.sample_id} ({s.split === 'held_out_test' ? 'TEST EVENT' : 'TRAIN'})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">
                UrbanSARFloods SAR Chip (256×256)
              </label>
              <select
                value={selectedUrban}
                onChange={(e) => {
                  setSelectedUrban(e.target.value)
                  runUrbanSar(e.target.value)
                }}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
              >
                <option value="">Select UrbanSARFloods chip...</option>
                {samples.urbansarfloods_files?.map((f) => (
                  <option key={f} value={f}>
                    {f.split('/').pop()}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">
                Upload GeoTIFF / Satellite Image
              </label>
              <label className="flex items-center justify-center gap-2 w-full bg-slate-950 hover:bg-slate-800 border border-dashed border-slate-700 hover:border-cyan-500/60 rounded-lg px-3 py-2 text-xs text-slate-300 cursor-pointer transition">
                <Upload className="w-3.5 h-3.5 text-cyan-400" />
                <span>Upload .tif / .png</span>
                <input type="file" accept=".tif,.tiff,.png,.jpg,.jpeg" onChange={handleUpload} className="hidden" />
              </label>
            </div>
          </div>
        </div>

        {/* Training Summary Card */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 flex flex-col justify-between">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
            <Cpu className="w-4 h-4 text-violet-400" />
            Model & Zero-Leakage Split
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="bg-slate-950/80 rounded-lg p-2.5 border border-slate-800/80">
              <div className="text-slate-400">Held-out Test IoU</div>
              <div className="text-lg font-bold text-cyan-400 font-mono">
                {tm.held_out_test_mean_iou != null ? tm.held_out_test_mean_iou : '—'}
              </div>
            </div>
            <div className="bg-slate-950/80 rounded-lg p-2.5 border border-slate-800/80">
              <div className="text-slate-400">Train Loss</div>
              <div className="text-lg font-bold text-emerald-400 font-mono">
                {tm.final_train_loss != null ? tm.final_train_loss : '—'}
              </div>
            </div>
          </div>
          <p className="text-[11px] text-slate-400 mt-3 leading-relaxed">
            Trained on <span className="text-slate-200">{(tm.train_events || []).join(', ')}</span>; strictly evaluated on unseen flood event{' '}
            <span className="text-cyan-300">{(tm.held_out_test_events || []).join(', ')}</span>.
          </p>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 bg-rose-500/10 border border-rose-500/40 text-rose-300 rounded-xl px-4 py-3 text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && (
        <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-10 text-center text-sm text-cyan-300 animate-pulse">
          Running ResNet-34 U-Net 4-way TTA inference...
        </div>
      )}

      {!loading && result && (
        <>
          {/* Metrics Row */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400">Flooded Area</div>
              <div className="text-2xl font-bold text-cyan-400 font-mono mt-1">
                {result.flooded_area_percent}%
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                {result.flooded_area_km2 != null ? `${result.flooded_area_km2} km²` : 'No CRS scale'}
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400">Model Confidence</div>
              <div className="text-2xl font-bold text-emerald-400 font-mono mt-1">
                {result.confidence_percent}%
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                TTA σ = {result.mean_tta_uncertainty}
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400">IoU vs Ground Truth</div>
              <div className="text-2xl font-bold text-violet-400 font-mono mt-1">
                {result.iou_vs_ground_truth != null ? result.iou_vs_ground_truth : 'N/A'}
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                {result.sample_meta?.split || 'Inference only'}
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400">Georeference</div>
              <div className="text-sm font-semibold text-slate-200 font-mono mt-1.5">
                {result.crs || 'Unprojected'}
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                {result.pixel_resolution_m ? `${result.pixel_resolution_m.toFixed(1)}m/px` : 'Pixel space'}
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400">Event / Source</div>
              <div className="text-sm font-semibold text-slate-200 truncate mt-1.5">
                {result.sample_meta?.event_id || result.sample_meta?.dataset || result.sample_meta?.filename || 'Upload'}
              </div>
              <div className="mt-1">
                <ProvenanceBadge type={result.provenance} />
              </div>
            </div>
          </div>

          {/* Side-by-Side Image Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { title: 'Original Satellite (RGB / SAR)', src: result.images.original_b64, note: 'Input Sentinel tile' },
              { title: 'Predicted Flood Overlay', src: result.images.overlay_b64, note: 'Cyan = p(flood) ≥ 0.50' },
              { title: 'Flood Probability Mask', src: result.images.probability_mask_b64, note: 'Continuous probability [0, 1]' },
              { title: 'TTA Uncertainty Heatmap', src: result.images.uncertainty_b64, note: 'Amber = high model variance' },
            ].map((panel) => (
              <div key={panel.title} className="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden">
                <div className="px-3.5 py-2.5 border-b border-slate-800 flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-200">{panel.title}</span>
                  <Layers className="w-3.5 h-3.5 text-slate-500" />
                </div>
                <div className="aspect-square bg-slate-950 flex items-center justify-center">
                  <img src={panel.src} alt={panel.title} className="w-full h-full object-cover" />
                </div>
                <div className="px-3.5 py-2 text-[11px] text-slate-400 bg-slate-950/60">{panel.note}</div>
              </div>
            ))}
          </div>

          {result.images.ground_truth_b64 && (
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 flex flex-col sm:flex-row items-center gap-4">
              <img
                src={result.images.ground_truth_b64}
                alt="Ground Truth Flood Mask"
                className="w-32 h-32 rounded-lg border border-slate-700 object-cover shrink-0"
              />
              <div>
                <div className="flex items-center gap-2 text-sm font-semibold text-white">
                  <ShieldCheck className="w-4 h-4 text-cyan-400" />
                  Reference Copernicus EMS Ground-Truth Flood Mask
                </div>
                <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                  Permanent water bodies (LULC class 80 / mask value 2) are excluded from the target flood class (mask value 1) so the model learns active floodwater rather than static rivers.
                </p>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
