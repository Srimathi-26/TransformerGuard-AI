import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  CalendarPlus,
  MapPin,
  Thermometer,
  Zap,
  Wrench,
  AlertOctagon,
} from 'lucide-react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  BarChart,
  Bar,
} from 'recharts'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import type {
  AlertItem,
  BreakdownRecord,
  LoadingRecord,
  MaintenanceItem,
  Prediction,
  Transformer,
} from '../types'
import {
  Card,
  DemoBanner,
  LoadingState,
  PageHeader,
  RiskBadge,
  SourceBadge,
  StatusBadge,
} from '../components/ui'
import { RiskGauge } from '../components/RiskGauge'
import { ExplainableAI } from '../components/ExplainableAI'

interface DetailResponse {
  transformer: Transformer
  prediction: Prediction | null
  loading_history: LoadingRecord[]
  breakdown_history: BreakdownRecord[]
  maintenance_history: MaintenanceItem[]
  alerts: AlertItem[]
}

export function RiskAnalysisPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { notify } = useToast()

  const [detail, setDetail] = useState<DetailResponse | null>(null)
  const [selectorList, setSelectorList] = useState<{ transformer_id: string; district: string; risk_score: number }[]>([])
  const [loading, setLoading] = useState(true)

  const targetId = id || selectorList[0]?.transformer_id || 'TFR-001'

  useEffect(() => {
    api
      .get<{ items: Transformer[] }>('/api/transformers?page=1&page_size=40&sort_by=risk_score&sort_dir=desc')
      .then((res) =>
        setSelectorList(
          res.items.map((t) => ({
            transformer_id: t.transformer_id,
            district: t.district,
            risk_score: t.risk_score,
          }))
        )
      )
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (!targetId) return
    setLoading(true)
    api
      .get<DetailResponse>(`/api/transformers/${targetId}`)
      .then(setDetail)
      .catch((err) => notify(err instanceof Error ? err.message : 'Failed loading transformer.', 'error'))
      .finally(() => setLoading(false))
  }, [targetId, notify])

  if (loading || !detail) return <LoadingState label={`Analysing ${targetId}...`} />

  const { transformer: t, prediction: p, loading_history, breakdown_history, maintenance_history, alerts } = detail

  const breakdownByFault: Record<string, number> = {}
  breakdown_history.forEach((b) => {
    breakdownByFault[b.fault_type] = (breakdownByFault[b.fault_type] || 0) + 1
  })
  const faultChart = Object.entries(breakdownByFault).map(([fault, count]) => ({
    fault: fault.length > 20 ? `${fault.slice(0, 18)}…` : fault,
    count,
  }))

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Risk Analysis — ${t.transformer_id}`}
        subtitle={`${t.district} • ${t.location} (${t.zone_type} Feeder ${t.feeder_code})`}
        actions={
          <>
            <button
              onClick={() => navigate('/transformers')}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-navy hover:bg-slate-50"
            >
              <ArrowLeft className="h-4 w-4" /> Back
            </button>
            <select
              value={t.transformer_id}
              onChange={(e) => navigate(`/risk-analysis/${e.target.value}`)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-navy"
            >
              {selectorList.map((s) => (
                <option key={s.transformer_id} value={s.transformer_id}>
                  {s.transformer_id} — {s.district} ({s.risk_score.toFixed(1)})
                </option>
              ))}
            </select>
            <button
              onClick={() => navigate(`/maintenance?transformer=${t.transformer_id}`)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold shadow-sm"
            >
              <CalendarPlus className="h-4 w-4" /> Schedule Maintenance
            </button>
          </>
        }
      />

      {t.is_synthetic && <DemoBanner />}

      {/* Top Overview Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-6 flex flex-col items-center justify-center">
          <div className="flex items-center gap-2 mb-2">
            <SourceBadge source={p?.model_source || t.score_source} isSynthetic={t.is_synthetic} />
          </div>
          <RiskGauge score={t.risk_score} category={t.risk_category} />
          <div className="text-center mt-2">
            <div className="text-xs text-slate-500">
              Estimated Failure Probability:{' '}
              <strong className="text-navy">
                {p?.failure_probability !== null && p?.failure_probability !== undefined
                  ? `${(p.failure_probability * 100).toFixed(1)}%`
                  : 'N/A (Heuristic Demo)'}
              </strong>
            </div>
            <div className="text-xs text-slate-500 mt-1">
              Priority: <strong className="text-navy">{p?.inspection_priority || 'Routine Check'}</strong>
            </div>
          </div>
        </Card>

        <Card className="p-5 lg:col-span-2">
          <h3 className="text-sm font-bold text-navy mb-4">Asset Specifications & Condition</h3>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-xs">
            {[
              { icon: MapPin, label: 'District / Zone', val: `${t.district} (${t.zone_type})` },
              { icon: Zap, label: 'Rated Capacity', val: `${t.capacity_kva} kVA` },
              { icon: AlertOctagon, label: 'Peak Loading', val: `${t.peak_loading_pct.toFixed(1)}%` },
              { icon: Thermometer, label: 'Top-Oil Temp', val: t.temperature_c !== null ? `${t.temperature_c.toFixed(1)} °C` : 'Unavailable' },
              { icon: Wrench, label: 'Last Maintenance', val: t.last_maintenance_date || 'Not recorded' },
              { icon: AlertOctagon, label: 'Breakdowns', val: `${t.historical_breakdown_count} recorded` },
            ].map(({ icon: Icon, label, val }) => (
              <div key={label} className="rounded-xl bg-slate-50 border border-slate-200/70 p-3.5">
                <div className="flex items-center gap-1.5 text-slate-500 mb-1">
                  <Icon className="h-3.5 w-3.5" /> {label}
                </div>
                <div className="text-sm font-bold text-navy">{val}</div>
              </div>
            ))}
          </div>
          {t.work_notes && (
            <div className="mt-4 rounded-xl bg-blue-50/70 border border-blue-200/60 p-3 text-xs text-slate-700">
              <strong className="text-navy">Field Notes:</strong> {t.work_notes}
            </div>
          )}
        </Card>
      </div>

      {/* Explainable AI Panel */}
      <ExplainableAI
        factors={p?.contributing_factors || []}
        modelSource={p?.model_source || t.score_source}
        isSimulated={p?.is_simulated ?? t.is_synthetic}
        recommendedAction={
          p?.recommended_action || 'Run AI prediction to generate tailored recommendations.'
        }
      />

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-3">Historical Loading Trend (%)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={loading_history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month_label" tick={{ fontSize: 10, fill: '#64748B' }} />
                <YAxis domain={[0, 140]} tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Line type="monotone" dataKey="peak_loading_pct" stroke="#DC2626" strokeWidth={2.5} name="Peak %" />
                <Line type="monotone" dataKey="avg_loading_pct" stroke="#2563EB" strokeWidth={2} name="Avg %" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-3">Breakdown Fault Distribution</h3>
          {faultChart.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-sm text-slate-500">
              No breakdown events recorded for this transformer.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={faultChart} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 10 }} />
                  <YAxis dataKey="fault" type="category" width={130} tick={{ fontSize: 10 }} />
                  <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                  <Bar dataKey="count" fill="#7C3AED" radius={[0, 6, 6, 0]} name="Events" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      {/* Breakdown & Maintenance Timelines */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-3">Breakdown History ({breakdown_history.length})</h3>
          {breakdown_history.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No breakdowns logged.</p>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto">
              {breakdown_history.map((b) => (
                <div key={b.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-navy">{b.fault_type}</span>
                    <RiskBadge category={b.severity} />
                  </div>
                  <div className="text-slate-500 mt-1">
                    {b.breakdown_date} • Downtime: {b.downtime_hours}h
                  </div>
                  {b.cause_notes && <p className="text-slate-600 mt-1">{b.cause_notes}</p>}
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-3">Maintenance & Alerts Timeline</h3>
          <div className="space-y-2.5 max-h-72 overflow-y-auto">
            {maintenance_history.map((m) => (
              <div key={`m-${m.id}`} className="rounded-xl border border-blue-200/70 bg-blue-50/40 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-navy">{m.maintenance_code} • {m.maintenance_type}</span>
                  <StatusBadge status={m.status} />
                </div>
                <p className="text-slate-700 mt-1">{m.description}</p>
                <p className="text-slate-500 mt-1">
                  Scheduled: {m.scheduled_date} • Tech: {m.technician_name || 'Unassigned'}
                </p>
              </div>
            ))}
            {alerts.map((a) => (
              <div key={`a-${a.id}`} className="rounded-xl border border-red-200/70 bg-red-50/30 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-red-700">{a.alert_code} • {a.category}</span>
                  <StatusBadge status={a.status} />
                </div>
                <p className="text-slate-700 mt-1">{a.description}</p>
              </div>
            ))}
            {maintenance_history.length === 0 && alerts.length === 0 && (
              <p className="text-xs text-slate-500 py-4">No maintenance orders or alerts linked yet.</p>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
