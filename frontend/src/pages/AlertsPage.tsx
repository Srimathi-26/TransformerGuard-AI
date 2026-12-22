import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Check, CheckCheck, RefreshCw, Search, ShieldAlert } from 'lucide-react'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import type { AlertItem } from '../types'
import {
  Card,
  DemoBanner,
  EmptyState,
  LoadingState,
  PageHeader,
  RiskBadge,
  StatusBadge,
} from '../components/ui'

interface AlertsResponse {
  counts: { new: number; acknowledged: number; resolved: number }
  items: AlertItem[]
}

export function AlertsPage() {
  const navigate = useNavigate()
  const { notify } = useToast()

  const [data, setData] = useState<AlertsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [severity, setSeverity] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [generating, setGenerating] = useState(false)

  const loadAlerts = useCallback(async () => {
    setLoading(true)
    try {
      const qs = new URLSearchParams()
      if (search.trim()) qs.set('search', search.trim())
      if (severity) qs.set('severity', severity)
      if (statusFilter) qs.set('status', statusFilter)
      const res = await api.get<AlertsResponse>(`/api/alerts?${qs.toString()}`)
      setData(res)
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed loading alerts.', 'error')
    } finally {
      setLoading(false)
    }
  }, [search, severity, statusFilter, notify])

  useEffect(() => {
    loadAlerts()
  }, [loadAlerts])

  const act = async (id: number, action: 'acknowledge' | 'resolve') => {
    try {
      await api.put(`/api/alerts/${id}/${action}`)
      notify(`Alert ${action === 'acknowledge' ? 'acknowledged' : 'resolved'}.`, 'success')
      window.dispatchEvent(new Event('tg-alerts-changed'))
      loadAlerts()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Action failed.', 'error')
    }
  }

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const res = await api.post<{ message: string }>('/api/alerts/generate')
      notify(res.message, 'success')
      window.dispatchEvent(new Event('tg-alerts-changed'))
      loadAlerts()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Alert scan failed.', 'error')
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Alert Management"
        subtitle="Review model-driven failure risk alerts and threshold conditions across distribution transformers."
        actions={
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="inline-flex items-center gap-2 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold shadow-sm disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${generating ? 'animate-spin' : ''}`} />
            Scan & Generate Alerts
          </button>
        }
      />

      <DemoBanner />

      {/* Counts */}
      {data && (
        <div className="grid grid-cols-3 gap-4">
          {[
            { label: 'New Alerts', val: data.counts.new, color: 'text-red-600' },
            { label: 'Acknowledged', val: data.counts.acknowledged, color: 'text-[#7C3AED]' },
            { label: 'Resolved', val: data.counts.resolved, color: 'text-emerald-600' },
          ].map((c) => (
            <Card key={c.label} className="p-4">
              <div className={`text-2xl font-bold ${c.color}`}>{c.val}</div>
              <div className="text-xs font-semibold text-slate-600 mt-0.5">{c.label}</div>
            </Card>
          ))}
        </div>
      )}

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search alert ID, transformer, location..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-sm"
            />
          </div>
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm"
          >
            <option value="">All Severities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="New">New</option>
            <option value="Acknowledged">Acknowledged</option>
            <option value="Resolved">Resolved</option>
          </select>
        </div>
      </Card>

      {/* Alert List */}
      <Card className="overflow-hidden">
        {loading ? (
          <LoadingState label="Loading alerts..." />
        ) : !data || data.items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={ShieldAlert}
              title="No matching alerts"
              description="Adjust filters or run Scan & Generate Alerts to evaluate current risk and loading thresholds."
            />
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {data.items.map((a) => (
              <div key={a.id} className="p-4 hover:bg-slate-50/70 transition flex flex-col lg:flex-row lg:items-center gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <span className="font-mono text-xs font-bold text-slate-500">{a.alert_code}</span>
                    <button
                      onClick={() => navigate(`/risk-analysis/${a.transformer_id}`)}
                      className="text-xs font-bold text-electric hover:underline"
                    >
                      {a.transformer_id} ({a.district})
                    </button>
                    <RiskBadge category={a.severity} />
                    <StatusBadge status={a.status} />
                    <span className="text-[11px] bg-slate-100 text-slate-600 rounded-md px-2 py-0.5 font-medium">
                      {a.category}
                    </span>
                  </div>
                  <p className="text-sm text-slate-800">{a.description}</p>
                  <p className="text-xs text-slate-500 mt-1">
                    <strong className="text-navy">Action:</strong> {a.recommended_action}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-1">
                    Location: {a.location} • Source: {a.source} • Generated:{' '}
                    {new Date(a.generated_at).toLocaleString()}
                    {a.acknowledged_by && ` • Ack by ${a.acknowledged_by}`}
                    {a.resolved_by && ` • Resolved by ${a.resolved_by}`}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {a.status === 'New' && (
                    <button
                      onClick={() => act(a.id, 'acknowledge')}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-violet-300 bg-violet-50 hover:bg-violet-100 text-violet-800 px-3 py-1.5 text-xs font-semibold"
                    >
                      <Check className="h-3.5 w-3.5" /> Acknowledge
                    </button>
                  )}
                  {a.status !== 'Resolved' && (
                    <button
                      onClick={() => act(a.id, 'resolve')}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-1.5 text-xs font-semibold"
                    >
                      <CheckCheck className="h-3.5 w-3.5" /> Resolve
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}
