import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  AlertOctagon,
  BrainCircuit,
  CalendarCheck2,
  CheckCircle2,
  Cpu,
  Database,
  FileDown,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../services/api'
import type { AlertItem, MaintenanceItem, Prediction } from '../types'
import {
  Card,
  DemoBanner,
  LoadingState,
  PageHeader,
  RiskBadge,
  SourceBadge,
  StatusBadge,
} from '../components/ui'

interface DashboardSummary {
  kpis: {
    total_transformers: number
    high_risk_transformers: number
    medium_risk_transformers: number
    low_risk_transformers: number
    active_alerts: number
    scheduled_maintenance: number
    avg_risk_score: number
  }
  data_notice: {
    contains_synthetic: boolean
    synthetic_count: number
    disclaimer: string
  }
  model_summary: {
    trained: boolean
    model_name: string
    model_source: string
    is_simulated: boolean
    roc_auc: number | null
    f1_score: number | null
    trained_at: string | null
  }
  recent_alerts: AlertItem[]
  recent_maintenance: MaintenanceItem[]
  recently_analysed: Prediction[]
}

interface DashboardCharts {
  risk_distribution: { name: string; category: string; value: number; color: string }[]
  monthly_breakdowns: { month: string; breakdowns: number }[]
  loading_trend: { month: string; peak_loading: number; avg_loading: number; temperature_c: number | null }[]
  district_risk: { district: string; High: number; Medium: number; Low: number; total: number }[]
  high_risk_ranking: { transformer_id: string; district: string; risk_score: number; risk_category: string; peak_loading_pct: number }[]
  maintenance_status: { status: string; count: number; color: string }[]
}

export function DashboardPage() {
  const navigate = useNavigate()
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [charts, setCharts] = useState<DashboardCharts | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([
      api.get<DashboardSummary>('/api/dashboard/summary'),
      api.get<DashboardCharts>('/api/dashboard/charts'),
    ])
      .then(([s, c]) => {
        if (active) {
          setSummary(s)
          setCharts(c)
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load dashboard.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  if (loading) return <LoadingState label="Loading grid health dashboard..." />
  if (error || !summary || !charts) {
    return (
      <Card className="p-6 text-red-700 bg-red-50 border-red-200">
        {error || 'Unable to load dashboard telemetry.'}
      </Card>
    )
  }

  const kpiCards = [
    {
      label: 'Total Transformers',
      value: summary.kpis.total_transformers,
      sub: 'Active fleet monitored',
      icon: Cpu,
      accent: 'text-navy bg-slate-100',
      onClick: () => navigate('/transformers'),
    },
    {
      label: 'High-Risk (70–100)',
      value: summary.kpis.high_risk_transformers,
      sub: 'Immediate review priority',
      icon: AlertOctagon,
      accent: 'text-red-600 bg-red-50',
      valueColor: 'text-red-600',
      onClick: () => navigate('/transformers?risk=High'),
    },
    {
      label: 'Medium-Risk (40–69)',
      value: summary.kpis.medium_risk_transformers,
      sub: 'Preventive watch list',
      icon: Activity,
      accent: 'text-[#7C3AED] bg-violet-50',
      valueColor: 'text-[#7C3AED]',
      onClick: () => navigate('/transformers?risk=Medium'),
    },
    {
      label: 'Low-Risk (0–39)',
      value: summary.kpis.low_risk_transformers,
      sub: 'Normal operating state',
      icon: CheckCircle2,
      accent: 'text-emerald-600 bg-emerald-50',
      valueColor: 'text-emerald-600',
      onClick: () => navigate('/transformers?risk=Low'),
    },
    {
      label: 'Active Alerts',
      value: summary.kpis.active_alerts,
      sub: 'New & acknowledged',
      icon: ShieldAlert,
      accent: 'text-rose-600 bg-rose-50',
      onClick: () => navigate('/alerts'),
    },
    {
      label: 'Scheduled Maintenance',
      value: summary.kpis.scheduled_maintenance,
      sub: 'Open inspection orders',
      icon: CalendarCheck2,
      accent: 'text-electric bg-blue-50',
      onClick: () => navigate('/maintenance'),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Distribution Grid Overview"
        subtitle="Real-time predictive health monitoring & preventive maintenance prioritization across Odisha feeders."
        actions={
          <>
            <button
              onClick={() => navigate('/predictions')}
              className="inline-flex items-center gap-2 rounded-xl bg-electric hover:bg-electric-hover text-white text-xs font-semibold px-3.5 py-2 transition shadow-sm"
            >
              <BrainCircuit className="h-4 w-4" /> Analyse Transformer
            </button>
            <button
              onClick={() => navigate('/transformers?risk=High')}
              className="inline-flex items-center gap-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-semibold px-3.5 py-2 transition shadow-sm"
            >
              <AlertOctagon className="h-4 w-4" /> View High-Risk
            </button>
            <button
              onClick={() => navigate('/datasets')}
              className="inline-flex items-center gap-2 rounded-xl bg-white hover:bg-slate-50 text-navy border border-slate-200 text-xs font-semibold px-3.5 py-2 transition"
            >
              <Database className="h-4 w-4" /> Upload Dataset
            </button>
            <button
              onClick={() => navigate('/maintenance')}
              className="inline-flex items-center gap-2 rounded-xl bg-white hover:bg-slate-50 text-navy border border-slate-200 text-xs font-semibold px-3.5 py-2 transition"
            >
              <CalendarCheck2 className="h-4 w-4" /> Schedule Maintenance
            </button>
            <button
              onClick={() => navigate('/analytics')}
              className="inline-flex items-center gap-2 rounded-xl bg-navy hover:bg-navy-light text-white text-xs font-semibold px-3.5 py-2 transition"
            >
              <FileDown className="h-4 w-4" /> Generate Report
            </button>
          </>
        }
      />

      {summary.data_notice.contains_synthetic && (
        <DemoBanner text={summary.data_notice.disclaimer} />
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpiCards.map((k) => {
          const Icon = k.icon
          return (
            <button
              key={k.label}
              onClick={k.onClick}
              className="text-left bg-white rounded-2xl border border-slate-200/80 p-4 shadow-card hover:shadow-card-hover hover:border-electric/40 transition-all group"
            >
              <div className="flex items-center justify-between mb-3">
                <div className={`h-9 w-9 rounded-xl flex items-center justify-center ${k.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
                <TrendingUp className="h-3.5 w-3.5 text-slate-300 group-hover:text-electric transition" />
              </div>
              <div className={`text-2xl font-bold tracking-tight ${k.valueColor || 'text-navy'}`}>
                {k.value.toLocaleString()}
              </div>
              <div className="text-xs font-semibold text-slate-700 mt-1">{k.label}</div>
              <div className="text-[11px] text-slate-400 mt-0.5">{k.sub}</div>
            </button>
          )
        })}
      </div>

      {/* AI Prediction Summary Banner */}
      <Card className="p-4 sm:p-5 bg-gradient-to-r from-navy to-navy-light text-white border-0">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div className="h-11 w-11 rounded-2xl bg-electric/90 flex items-center justify-center shrink-0">
              <BrainCircuit className="h-6 w-6 text-white" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-bold tracking-wide uppercase text-blue-200">
                  AI Prediction Engine Status
                </h2>
                <SourceBadge
                  source={summary.model_summary.model_source}
                  isSynthetic={summary.model_summary.is_simulated}
                />
              </div>
              <p className="text-base font-semibold mt-1">{summary.model_summary.model_name}</p>
              <p className="text-xs text-slate-300 mt-0.5">
                Fleet average risk score: <strong className="text-white">{summary.kpis.avg_risk_score.toFixed(1)} / 100</strong>
                {summary.model_summary.roc_auc !== null && (
                  <>
                    {' '}• ROC-AUC: <strong className="text-white">{summary.model_summary.roc_auc.toFixed(3)}</strong>
                  </>
                )}
                {summary.model_summary.f1_score !== null && (
                  <>
                    {' '}• F1-Score: <strong className="text-white">{summary.model_summary.f1_score.toFixed(3)}</strong>
                  </>
                )}
              </p>
            </div>
          </div>
          <button
            onClick={() => navigate('/model-performance')}
            className="self-start md:self-center rounded-xl bg-white/10 hover:bg-white/20 border border-white/15 px-4 py-2 text-xs font-semibold text-white transition"
          >
            Inspect Model Metrics →
          </button>
        </div>
      </Card>

      {/* Row 1 Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-1">Transformer Risk Distribution</h3>
          <p className="text-xs text-slate-500 mb-3">High (70–100) • Medium (40–69) • Low (0–39)</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.risk_distribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={88}
                  paddingAngle={3}
                >
                  {charts.risk_distribution.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-1">Monthly Breakdown History</h3>
          <p className="text-xs text-slate-500 mb-3">Recorded outage & fault events across fleet</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.monthly_breakdowns}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="breakdowns" fill="#2563EB" radius={[6, 6, 0, 0]} name="Breakdowns" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-1">Fleet Loading Trend</h3>
          <p className="text-xs text-slate-500 mb-3">Average peak & mean transformer load (%)</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.loading_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} domain={[0, 120]} />
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line
                  type="monotone"
                  dataKey="peak_loading"
                  stroke="#DC2626"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                  name="Peak Load %"
                />
                <Line
                  type="monotone"
                  dataKey="avg_loading"
                  stroke="#2563EB"
                  strokeWidth={2}
                  dot={{ r: 2 }}
                  name="Avg Load %"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Row 2 Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-5 lg:col-span-2">
          <h3 className="text-sm font-bold text-navy mb-1">District-Wise Transformer Risk</h3>
          <p className="text-xs text-slate-500 mb-3">Stacked asset risk counts across Odisha districts</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.district_risk}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="district" tick={{ fontSize: 10, fill: '#475569' }} angle={-20} textAnchor="end" height={50} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="High" stackId="a" fill="#DC2626" name="High Risk" />
                <Bar dataKey="Medium" stackId="a" fill="#7C3AED" name="Medium Risk" />
                <Bar dataKey="Low" stackId="a" fill="#16A34A" radius={[5, 5, 0, 0]} name="Low Risk" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-1">Maintenance Work Status</h3>
          <p className="text-xs text-slate-500 mb-3">Open & completed preventive orders</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.maintenance_status}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="status" tick={{ fontSize: 10, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} />
                <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="count" radius={[6, 6, 0, 0]} name="Orders">
                  {charts.maintenance_status.map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* High-risk ranking bar chart */}
      <Card className="p-5">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="text-sm font-bold text-navy">Top 10 High-Risk Transformer Ranking</h3>
            <p className="text-xs text-slate-500">Click a bar or transformer row below to inspect explainable AI factors</p>
          </div>
          <button
            onClick={() => navigate('/predictions')}
            className="text-xs font-semibold text-electric hover:underline"
          >
            View full ranking →
          </button>
        </div>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.high_risk_ranking}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="transformer_id" tick={{ fontSize: 11, fill: '#334155', fontWeight: 600 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#64748B' }} />
              <Tooltip contentStyle={{ borderRadius: 10, fontSize: 12 }} />
              <Bar
                dataKey="risk_score"
                name="Risk Score"
                radius={[6, 6, 0, 0]}
                className="cursor-pointer"
                onClick={(d) => d?.transformer_id && navigate(`/risk-analysis/${d.transformer_id}`)}
              >
                {charts.high_risk_ranking.map((entry, idx) => (
                  <Cell
                    key={idx}
                    fill={entry.risk_score >= 70 ? '#DC2626' : entry.risk_score >= 40 ? '#7C3AED' : '#16A34A'}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Bottom 3 operational feed cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-navy">High-Risk Alerts</h3>
            <button onClick={() => navigate('/alerts')} className="text-xs font-semibold text-electric hover:underline">
              Manage
            </button>
          </div>
          <div className="space-y-2.5">
            {summary.recent_alerts.map((a) => (
              <div
                key={a.id}
                onClick={() => navigate(`/risk-analysis/${a.transformer_id}`)}
                className="cursor-pointer rounded-xl border border-slate-200/80 p-3 hover:bg-slate-50 transition"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-navy">{a.transformer_id} • {a.district}</span>
                  <StatusBadge status={a.status} />
                </div>
                <p className="text-xs text-slate-600 mt-1 line-clamp-2">{a.category}: {a.description}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-navy">Recent Maintenance Activity</h3>
            <button onClick={() => navigate('/maintenance')} className="text-xs font-semibold text-electric hover:underline">
              Schedule
            </button>
          </div>
          <div className="space-y-2.5">
            {summary.recent_maintenance.map((m) => (
              <div key={m.id} className="rounded-xl border border-slate-200/80 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-navy">{m.maintenance_code} • {m.transformer_id}</span>
                  <StatusBadge status={m.status} />
                </div>
                <p className="text-xs text-slate-600 mt-1 line-clamp-1">{m.description}</p>
                <p className="text-[11px] text-slate-400 mt-1">
                  {m.technician_name || 'Unassigned'} • Due {m.scheduled_date}
                </p>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-navy">Recently Analysed Transformers</h3>
            <button onClick={() => navigate('/predictions')} className="text-xs font-semibold text-electric hover:underline">
              All
            </button>
          </div>
          <div className="space-y-2.5">
            {summary.recently_analysed.map((p) => (
              <div
                key={p.transformer_id}
                onClick={() => navigate(`/risk-analysis/${p.transformer_id}`)}
                className="cursor-pointer flex items-center justify-between rounded-xl border border-slate-200/80 p-3 hover:bg-slate-50 transition"
              >
                <div className="min-w-0">
                  <div className="text-xs font-bold text-navy">{p.transformer_id}</div>
                  <div className="text-[11px] text-slate-500 truncate">{p.district} • {p.peak_loading_pct.toFixed(1)}% load</div>
                </div>
                <RiskBadge category={p.risk_category} score={p.risk_score} />
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
