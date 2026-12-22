import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BrainCircuit, Eye, Play, RefreshCw, Sparkles } from 'lucide-react'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import type { Prediction } from '../types'
import {
  Card,
  DemoBanner,
  LoadingState,
  PageHeader,
  RiskBadge,
  SourceBadge,
} from '../components/ui'
import { ExplainableAI } from '../components/ExplainableAI'

interface ModelStatus {
  artifact_available: boolean
  model_trained: boolean
  remote_train_loaded: boolean
  remote_manifest_configured: boolean
  latest_evaluation: {
    model_name: string
    model_source: string
    is_simulated: boolean
    roc_auc: number | null
  } | null
}

export function PredictionsPage() {
  const navigate = useNavigate()
  const { notify } = useToast()

  const [status, setStatus] = useState<ModelStatus | null>(null)
  const [rankings, setRankings] = useState<Prediction[]>([])
  const [riskFilter, setRiskFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState<string | null>(null)
  const [selectedPred, setSelectedPred] = useState<Prediction | null>(null)
  const [algorithm, setAlgorithm] = useState<'RandomForest' | 'GradientBoosting'>('RandomForest')

  const loadAll = useCallback(async () => {
    setLoading(true)
    try {
      const qs = new URLSearchParams({ limit: '150' })
      if (riskFilter) qs.set('risk_category', riskFilter)
      const [s, r] = await Promise.all([
        api.get<ModelStatus>('/api/model/status'),
        api.get<{ count: number; rankings: Prediction[] }>(`/api/model/rankings?${qs.toString()}`),
      ])
      setStatus(s)
      setRankings(r.rankings)
      setSelectedPred((prev) => {
        if (prev && r.rankings.some((x) => x.transformer_id === prev.transformer_id)) {
          return r.rankings.find((x) => x.transformer_id === prev.transformer_id) || r.rankings[0] || null
        }
        return r.rankings[0] || null
      })
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to load predictions.', 'error')
    } finally {
      setLoading(false)
    }
  }, [riskFilter, notify])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  const handleTrainDemo = async () => {
    setBusy('train_demo')
    try {
      const res = await api.post<{ message: string }>('/api/model/train', {
        source: 'synthetic_demo',
        algorithm,
      })
      notify(res.message, 'success')
      await loadAll()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Training failed.', 'error')
    } finally {
      setBusy(null)
    }
  }

  const handleRunPredictions = async () => {
    setBusy('predict')
    try {
      const res = await api.post<{
        predicted_count: number
        high_risk_count: number
        alerts_created: number
        is_simulated: boolean
      }>('/api/model/predict', { refresh_alerts: true })
      notify(
        `Scored ${res.predicted_count} transformers (${res.high_risk_count} high-risk). Created ${res.alerts_created} new alert(s).`,
        'success'
      )
      window.dispatchEvent(new Event('tg-alerts-changed'))
      await loadAll()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Prediction failed.', 'error')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Failure Prediction & Risk Ranking"
        subtitle="Generate Random Forest / Gradient Boosting failure-risk probabilities and inspect per-transformer explanations."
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
              onClick={handleTrainDemo}
              disabled={busy !== null}
              className="inline-flex items-center gap-2 rounded-xl bg-navy hover:bg-navy-light text-white px-3.5 py-2 text-xs font-semibold transition disabled:opacity-60"
            >
              <Sparkles className="h-4 w-4" />
              {busy === 'train_demo' ? 'Training Demo Model...' : 'Train Demo Model'}
            </button>
            <button
              onClick={handleRunPredictions}
              disabled={busy !== null}
              className="inline-flex items-center gap-2 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold transition shadow-sm disabled:opacity-60"
            >
              {busy === 'predict' ? (
                <RefreshCw className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4" />
              )}
              {busy === 'predict' ? 'Scoring Fleet...' : 'Run Predictions & Alerts'}
            </button>
          </>
        }
      />

      <DemoBanner text="SIMULATED DEMONSTRATION DATA – Demo ML models trained on synthetic labels are clearly flagged and must not be confused with operational DISCOM models." />

      {/* Active Model Strip */}
      {status && (
        <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-electric/10 text-electric flex items-center justify-center">
              <BrainCircuit className="h-5 w-5" />
            </div>
            <div>
              <div className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
                Active Scoring Engine
              </div>
              <div className="text-sm font-bold text-navy">
                {status.latest_evaluation?.model_name || 'Heuristic Demo Baseline (No ML model trained yet)'}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <SourceBadge
              source={status.latest_evaluation?.model_source || 'SIMULATED_DEMO'}
              isSynthetic={status.latest_evaluation?.is_simulated ?? true}
            />
            {status.latest_evaluation?.roc_auc !== null && status.latest_evaluation?.roc_auc !== undefined && (
              <span className="text-xs font-semibold bg-slate-100 text-navy px-2.5 py-1 rounded-lg">
                ROC-AUC: {status.latest_evaluation.roc_auc.toFixed(3)}
              </span>
            )}
          </div>
        </Card>
      )}

      {/* Selected Transformer Explainable AI Panel */}
      {selectedPred && (
        <div className="space-y-2">
          <div className="flex items-center justify-between px-1">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Selected: {selectedPred.transformer_id} ({selectedPred.district} — {selectedPred.location})
            </span>
            <button
              onClick={() => navigate(`/risk-analysis/${selectedPred.transformer_id}`)}
              className="text-xs font-semibold text-electric hover:underline inline-flex items-center gap-1"
            >
              <Eye className="h-3.5 w-3.5" /> Open Full Risk Profile
            </button>
          </div>
          <ExplainableAI
            factors={selectedPred.contributing_factors}
            modelSource={selectedPred.model_source}
            isSimulated={selectedPred.is_simulated}
            recommendedAction={selectedPred.recommended_action}
          />
        </div>
      )}

      {/* Ranked Prediction Table */}
      <Card className="overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-navy">Ranked Transformer Risk List</h3>
            <p className="text-xs text-slate-500">Click any row to view its individual Explainable AI factor chart above.</p>
          </div>
          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium"
          >
            <option value="">All Categories</option>
            <option value="High">High Risk (70–100)</option>
            <option value="Medium">Medium Risk (40–69)</option>
            <option value="Low">Low Risk (0–39)</option>
          </select>
        </div>

        {loading ? (
          <LoadingState label="Loading risk rankings..." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase font-semibold">
                <tr>
                  <th className="py-3 px-4">Rank</th>
                  <th className="py-3 px-3">Transformer ID</th>
                  <th className="py-3 px-3">District</th>
                  <th className="py-3 px-3">Failure Prob.</th>
                  <th className="py-3 px-3">Risk Score</th>
                  <th className="py-3 px-3">Inspection Priority</th>
                  <th className="py-3 px-3">Peak Load</th>
                  <th className="py-3 px-3">Breakdowns</th>
                  <th className="py-3 px-3">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rankings.map((p) => {
                  const isSel = selectedPred?.transformer_id === p.transformer_id
                  return (
                    <tr
                      key={p.transformer_id}
                      onClick={() => setSelectedPred(p)}
                      className={`cursor-pointer transition ${
                        isSel ? 'bg-blue-50/80' : 'hover:bg-slate-50'
                      }`}
                    >
                      <td className="py-3 px-4 font-bold text-slate-500">#{p.rank_position ?? '—'}</td>
                      <td className="py-3 px-3 font-bold text-electric">{p.transformer_id}</td>
                      <td className="py-3 px-3 text-slate-700">{p.district}</td>
                      <td className="py-3 px-3 font-mono font-semibold text-navy">
                        {p.failure_probability !== null
                          ? `${(p.failure_probability * 100).toFixed(1)}%`
                          : 'N/A (heuristic)'}
                      </td>
                      <td className="py-3 px-3">
                        <RiskBadge category={p.risk_category} score={p.risk_score} />
                      </td>
                      <td className="py-3 px-3 font-medium text-slate-700">{p.inspection_priority}</td>
                      <td className="py-3 px-3 text-slate-700">{p.peak_loading_pct.toFixed(1)}%</td>
                      <td className="py-3 px-3 font-semibold text-slate-700">{p.historical_breakdown_count}</td>
                      <td className="py-3 px-3">
                        <SourceBadge source={p.model_source} isSynthetic={p.is_simulated} />
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
