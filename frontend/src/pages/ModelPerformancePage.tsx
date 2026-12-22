import { useCallback, useEffect, useState } from 'react'
import { BrainCircuit, Play, Sparkles } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import type { ModelEvaluation } from '../types'
import {
  Card,
  DemoBanner,
  EmptyState,
  LoadingState,
  PageHeader,
  SourceBadge,
} from '../components/ui'

interface MetricsResponse {
  has_trained_model: boolean
  message?: string
  latest: ModelEvaluation | null
  history: ModelEvaluation[]
}

export function ModelPerformancePage() {
  const { notify } = useToast()
  const [data, setData] = useState<MetricsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [training, setTraining] = useState<string | null>(null)
  const [algorithm, setAlgorithm] = useState<'RandomForest' | 'GradientBoosting'>('RandomForest')
  const [uploads, setUploads] = useState<{ id: number; filename: string; row_count: number }[]>([])
  const [selectedUploadId, setSelectedUploadId] = useState<number | ''>('')
  const [targetColumn, setTargetColumn] = useState('')

  const loadMetrics = useCallback(async () => {
    setLoading(true)
    try {
      const [res, ds] = await Promise.all([
        api.get<MetricsResponse>('/api/model/metrics'),
        api.get<{ uploaded_datasets?: { id: number; filename: string; row_count: number }[] }>('/api/dataset/status'),
      ])
      setData(res)
      setUploads(ds.uploaded_datasets || [])
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed loading model metrics.', 'error')
    } finally {
      setLoading(false)
    }
  }, [notify])

  useEffect(() => {
    loadMetrics()
  }, [loadMetrics])

  const trainModel = async (source: 'synthetic_demo' | 'remote' | 'uploaded') => {
    setTraining(source)
    try {
      const body: Record<string, unknown> = { source, algorithm }
      if (targetColumn.trim()) body.target_column = targetColumn.trim()
      if (source === 'uploaded') {
        if (!selectedUploadId) {
          notify('Select an uploaded CSV dataset first.', 'error')
          setTraining(null)
          return
        }
        body.dataset_id = Number(selectedUploadId)
      }
      const res = await api.post<{ message: string }>('/api/model/train', body)
      notify(res.message, 'success')
      await loadMetrics()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Training failed.', 'error')
    } finally {
      setTraining(null)
    }
  }

  if (loading) return <LoadingState label="Loading ML evaluation metrics..." />

  const ev = data?.latest

  return (
    <div className="space-y-5">
      <PageHeader
        title="Model Performance & Evaluation"
        subtitle="Real computed classification & ranking metrics with April–May 2026 time-aware validation strategy and baseline comparison."
        actions={
          <>
            <select
              value={algorithm}
              onChange={(e) => setAlgorithm(e.target.value as 'RandomForest' | 'GradientBoosting')}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-navy"
            >
              <option value="RandomForest">Random Forest Classifier</option>
              <option value="GradientBoosting">Gradient Boosting Classifier</option>
            </select>
            <button
              onClick={() => trainModel('remote')}
              disabled={training !== null}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 px-3.5 py-2 text-xs font-semibold text-navy disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" /> Train on Remote /train/
            </button>
            <button
              onClick={() => trainModel('synthetic_demo')}
              disabled={training !== null}
              className="inline-flex items-center gap-1.5 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold shadow-sm disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {training === 'synthetic_demo' ? 'Training...' : 'Train Demo Model (Synthetic)'}
            </button>
          </>
        }
      />

      {uploads.length > 0 && (
        <Card className="p-4 flex flex-wrap items-center gap-3">
          <span className="text-xs font-bold text-navy">Train on Uploaded CSV:</span>
          <select
            value={selectedUploadId}
            onChange={(e) => setSelectedUploadId(e.target.value === '' ? '' : Number(e.target.value))}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
          >
            <option value="">Select CSV...</option>
            {uploads.map((u) => (
              <option key={u.id} value={u.id}>{u.filename} ({u.row_count} rows)</option>
            ))}
          </select>
          <input
            value={targetColumn}
            onChange={(e) => setTargetColumn(e.target.value)}
            placeholder="Target column (optional auto-detect)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs w-60"
          />
          <button
            onClick={() => trainModel('uploaded')}
            disabled={training !== null || !selectedUploadId}
            className="inline-flex items-center gap-1.5 rounded-xl bg-navy hover:bg-navy-light text-white px-3 py-1.5 text-xs font-semibold disabled:opacity-40"
          >
            <Play className="h-3.5 w-3.5" /> Train on CSV
          </button>
        </Card>
      )}

      {!ev ? (
        <EmptyState
          icon={BrainCircuit}
          title="No model trained yet"
          description={
            data?.message ||
            'Connect your labelled remote Parquet dataset to train an operational model, or click "Train Demo Model (Synthetic)" to evaluate a real Random Forest on the 329 synthetic demonstration transformers.'
          }
          action={
            <button
              onClick={() => trainModel('synthetic_demo')}
              className="rounded-xl bg-electric hover:bg-electric-hover text-white px-4 py-2 text-xs font-semibold"
            >
              Train Demo Random Forest Now
            </button>
          }
        />
      ) : (
        <>
          {ev.is_simulated && (
            <DemoBanner text="SIMULATED DEMO EVALUATION METRICS – Computed by a real Random Forest / Gradient Boosting model trained ONLY on synthetic Odisha demo data." />
          )}

          {/* Metadata Header */}
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-lg font-bold text-navy">{ev.model_name}</h2>
                  <SourceBadge source={ev.model_source} isSynthetic={ev.is_simulated} />
                </div>
                <p className="text-xs text-slate-500 mt-1">{ev.dataset_description}</p>
                <p className="text-xs font-medium text-electric mt-1">Split: {ev.split_strategy}</p>
              </div>
              <div className="grid grid-cols-3 gap-3 text-center text-xs">
                <div className="rounded-xl bg-slate-50 px-3.5 py-2">
                  <div className="font-bold text-navy">{ev.dataset_size}</div>
                  <div className="text-[10px] text-slate-500">Total Rows</div>
                </div>
                <div className="rounded-xl bg-slate-50 px-3.5 py-2">
                  <div className="font-bold text-navy">{ev.train_size} / {ev.validation_size}</div>
                  <div className="text-[10px] text-slate-500">Train / Val</div>
                </div>
                <div className="rounded-xl bg-slate-50 px-3.5 py-2">
                  <div className="font-bold text-navy">{ev.training_duration_sec}s</div>
                  <div className="text-[10px] text-slate-500">Duration</div>
                </div>
              </div>
            </div>
          </Card>

          {/* Core Metrics */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            {[
              { label: 'Precision', val: ev.precision },
              { label: 'Recall', val: ev.recall },
              { label: 'F1-Score', val: ev.f1_score },
              { label: 'ROC-AUC', val: ev.roc_auc },
            ].map((m) => (
              <Card key={m.label} className="p-5">
                <div className="text-3xl font-bold text-navy">
                  {m.val !== null && m.val !== undefined ? m.val.toFixed(3) : 'N/A'}
                </div>
                <div className="text-xs font-semibold text-slate-500 mt-1">{m.label}</div>
              </Card>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Confusion Matrix */}
            <Card className="p-5">
              <h3 className="text-sm font-bold text-navy mb-3">Validation Confusion Matrix</h3>
              <div className="grid grid-cols-3 gap-2 text-center text-xs max-w-md mx-auto">
                <div />
                <div className="font-bold text-slate-500 py-2">Predicted: Normal</div>
                <div className="font-bold text-slate-500 py-2">Predicted: Failure</div>

                <div className="font-bold text-slate-500 flex items-center justify-end pr-2">Actual: Normal</div>
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4">
                  <div className="text-2xl font-bold text-emerald-700">{ev.confusion_matrix.tn ?? 0}</div>
                  <div className="text-[10px] text-emerald-700">True Negative</div>
                </div>
                <div className="rounded-xl bg-violet-50 border border-violet-200 p-4">
                  <div className="text-2xl font-bold text-[#7C3AED]">{ev.confusion_matrix.fp ?? 0}</div>
                  <div className="text-[10px] text-[#7C3AED]">False Positive</div>
                </div>

                <div className="font-bold text-slate-500 flex items-center justify-end pr-2">Actual: Failure</div>
                <div className="rounded-xl bg-red-50 border border-red-200 p-4">
                  <div className="text-2xl font-bold text-red-700">{ev.confusion_matrix.fn ?? 0}</div>
                  <div className="text-[10px] text-red-700">False Negative</div>
                </div>
                <div className="rounded-xl bg-blue-50 border border-blue-200 p-4">
                  <div className="text-2xl font-bold text-electric">{ev.confusion_matrix.tp ?? 0}</div>
                  <div className="text-[10px] text-electric">True Positive</div>
                </div>
              </div>
            </Card>

            {/* Precision@K / Recall@K */}
            <Card className="p-5">
              <h3 className="text-sm font-bold text-navy mb-3">Ranking Quality (Precision@K & Recall@K)</h3>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase font-semibold">
                  <tr>
                    <th className="py-2.5 px-3">Top-K</th>
                    <th className="py-2.5 px-3">True Hits</th>
                    <th className="py-2.5 px-3">Precision@K</th>
                    <th className="py-2.5 px-3">Recall@K</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.values(ev.ranking_metrics || {}).map((rk) => (
                    <tr key={rk.k}>
                      <td className="py-2.5 px-3 font-bold text-navy">Top {rk.k}</td>
                      <td className="py-2.5 px-3">{rk.hits}</td>
                      <td className="py-2.5 px-3 font-mono font-semibold text-electric">
                        {rk.precision_at_k !== null ? rk.precision_at_k.toFixed(3) : 'N/A'}
                      </td>
                      <td className="py-2.5 px-3 font-mono font-semibold text-emerald-700">
                        {rk.recall_at_k !== null ? rk.recall_at_k.toFixed(3) : 'N/A'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Global Feature Importance */}
            <Card className="p-5">
              <h3 className="text-sm font-bold text-navy mb-1">Global Feature Importance</h3>
              <p className="text-xs text-slate-500 mb-3">
                Model-level importance across all trees (distinct from individual transformer explanations).
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={ev.feature_importance.slice(0, 10)} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 10 }} />
                    <YAxis dataKey="feature" type="category" width={150} tick={{ fontSize: 10 }} />
                    <Tooltip formatter={(v: number) => `${(v * 100).toFixed(1)}%`} />
                    <Bar dataKey="importance" fill="#2563EB" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Baseline & Algorithm Comparison */}
            <Card className="p-5">
              <h3 className="text-sm font-bold text-navy mb-3">Model vs Baseline Comparison</h3>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase font-semibold">
                  <tr>
                    <th className="py-2.5 px-3">Model</th>
                    <th className="py-2.5 px-3">Precision</th>
                    <th className="py-2.5 px-3">Recall</th>
                    <th className="py-2.5 px-3">F1</th>
                    <th className="py-2.5 px-3">ROC-AUC</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {ev.comparison_models.map((cm) => (
                    <tr key={cm.model} className={cm.selected ? 'bg-blue-50/60 font-semibold' : ''}>
                      <td className="py-2.5 px-3 text-navy">
                        {cm.model} {cm.selected && <span className="text-[10px] text-electric">(Active)</span>}
                      </td>
                      <td className="py-2.5 px-3 font-mono">{cm.precision?.toFixed(3) ?? '—'}</td>
                      <td className="py-2.5 px-3 font-mono">{cm.recall?.toFixed(3) ?? '—'}</td>
                      <td className="py-2.5 px-3 font-mono">{cm.f1_score?.toFixed(3) ?? '—'}</td>
                      <td className="py-2.5 px-3 font-mono">{cm.roc_auc?.toFixed(3) ?? '—'}</td>
                    </tr>
                  ))}
                  {ev.baseline_metrics && (
                    <tr className="bg-slate-50 text-slate-600">
                      <td className="py-2.5 px-3">{ev.baseline_metrics.name || 'Rule Baseline'}</td>
                      <td className="py-2.5 px-3 font-mono">{ev.baseline_metrics.precision?.toFixed(3) ?? '—'}</td>
                      <td className="py-2.5 px-3 font-mono">{ev.baseline_metrics.recall?.toFixed(3) ?? '—'}</td>
                      <td className="py-2.5 px-3 font-mono">{ev.baseline_metrics.f1_score?.toFixed(3) ?? '—'}</td>
                      <td className="py-2.5 px-3 font-mono">{ev.baseline_metrics.roc_auc?.toFixed(3) ?? '—'}</td>
                    </tr>
                  )}
                </tbody>
              </table>
              {ev.notes && (
                <p className="text-[11px] text-slate-500 mt-4 bg-slate-50 rounded-xl p-3 border border-slate-200">
                  {ev.notes}
                </p>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
