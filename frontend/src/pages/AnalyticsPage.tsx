import { useCallback, useEffect, useState } from 'react'
import { Download, Printer } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import { Card, DemoBanner, LoadingState, PageHeader, RiskBadge } from '../components/ui'

interface ReportSummaryResponse {
  summary: {
    total_transformers: number
    high_risk: number
    medium_risk: number
    low_risk: number
    avg_risk_score: number
    active_alerts: number
    scheduled_maintenance: number
    completed_maintenance: number
    maintenance_completion_pct: number
    contains_synthetic: boolean
    disclaimer: string
  }
  district_breakdown: {
    district: string
    High: number
    Medium: number
    Low: number
    total: number
    avg_peak_loading: number
  }[]
  top_risk_transformers: {
    transformer_id: string
    district: string
    location: string
    capacity_kva: number
    peak_loading_pct: number
    temperature_c: number | null
    historical_breakdown_count: number
    risk_score: number
    risk_category: string
  }[]
}

export function AnalyticsPage() {
  const { notify } = useToast()
  const [district, setDistrict] = useState('')
  const [riskCategory, setRiskCategory] = useState('')
  const [allDistricts, setAllDistricts] = useState<string[]>([])
  const [data, setData] = useState<ReportSummaryResponse | null>(null)
  const [loading, setLoading] = useState(true)

  const loadReport = useCallback(async () => {
    setLoading(true)
    try {
      const qs = new URLSearchParams()
      if (district) qs.set('district', district)
      if (riskCategory) qs.set('risk_category', riskCategory)
      const res = await api.get<ReportSummaryResponse>(`/api/reports/summary?${qs.toString()}`)
      setData(res)
      if (allDistricts.length === 0) {
        setAllDistricts(res.district_breakdown.map((d) => d.district).sort())
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed loading analytics.', 'error')
    } finally {
      setLoading(false)
    }
  }, [district, riskCategory, notify, allDistricts.length])

  useEffect(() => {
    loadReport()
  }, [loadReport])

  const exportFile = async (format: 'csv' | 'pdf') => {
    try {
      const qs = new URLSearchParams({ format })
      if (district) qs.set('district', district)
      if (riskCategory) qs.set('risk_category', riskCategory)
      await api.download(`/api/reports/export?${qs.toString()}`, `transformerguard_report.${format}`)
      notify(`Downloaded ${format.toUpperCase()} report.`, 'success')
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Export failed.', 'error')
    }
  }

  if (loading || !data) return <LoadingState label="Generating analytics report..." />

  const pieData = [
    { name: 'High Risk', value: data.summary.high_risk, color: '#DC2626' },
    { name: 'Medium Risk', value: data.summary.medium_risk, color: '#7C3AED' },
    { name: 'Low Risk', value: data.summary.low_risk, color: '#16A34A' },
  ]

  return (
    <div className="space-y-5">
      <PageHeader
        title="Analytics & Reports"
        subtitle="Filtered fleet intelligence with downloadable CSV, executive PDF, and print-ready reporting."
        actions={
          <div className="flex flex-wrap gap-2 no-print">
            <button
              onClick={() => exportFile('csv')}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 px-3.5 py-2 text-xs font-semibold text-navy"
            >
              <Download className="h-4 w-4" /> Export CSV
            </button>
            <button
              onClick={() => exportFile('pdf')}
              className="inline-flex items-center gap-1.5 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold shadow-sm"
            >
              <Download className="h-4 w-4" /> Export PDF
            </button>
            <button
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-navy hover:bg-navy-light text-white px-3.5 py-2 text-xs font-semibold"
            >
              <Printer className="h-4 w-4" /> Print Report
            </button>
          </div>
        }
      />

      {data.summary.contains_synthetic && <DemoBanner text={data.summary.disclaimer} />}

      <Card className="p-4 no-print">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-xl">
          <select
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm"
          >
            <option value="">All Districts</option>
            {allDistricts.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
          <select
            value={riskCategory}
            onChange={(e) => setRiskCategory(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm"
          >
            <option value="">All Risk Categories</option>
            <option value="High">High Risk (70–100)</option>
            <option value="Medium">Medium Risk (40–69)</option>
            <option value="Low">Low Risk (0–39)</option>
          </select>
        </div>
      </Card>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { label: 'Total Assets', val: data.summary.total_transformers },
          { label: 'Avg Risk Score', val: `${data.summary.avg_risk_score.toFixed(1)} / 100` },
          { label: 'Active Alerts', val: data.summary.active_alerts },
          { label: 'Maint. Completion', val: `${data.summary.maintenance_completion_pct}%` },
        ].map((k) => (
          <Card key={k.label} className="p-4">
            <div className="text-2xl font-bold text-navy">{k.val}</div>
            <div className="text-xs font-semibold text-slate-500 mt-0.5">{k.label}</div>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-3">Filtered Risk Distribution</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={50} outerRadius={85} paddingAngle={3}>
                  {pieData.map((p, i) => (
                    <Cell key={i} fill={p.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5 lg:col-span-2">
          <h3 className="text-sm font-bold text-navy mb-3">District-Wise Risk & Avg Peak Load</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.district_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="district" tick={{ fontSize: 10 }} angle={-18} textAnchor="end" height={45} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="High" stackId="r" fill="#DC2626" />
                <Bar dataKey="Medium" stackId="r" fill="#7C3AED" />
                <Bar dataKey="Low" stackId="r" fill="#16A34A" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card className="overflow-hidden">
        <div className="p-4 border-b border-slate-200">
          <h3 className="text-sm font-bold text-navy">Top Risk Watchlist (Up to 50 Transformers)</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase font-semibold">
              <tr>
                <th className="py-2.5 px-4">Transformer ID</th>
                <th className="py-2.5 px-3">District</th>
                <th className="py-2.5 px-3">Location</th>
                <th className="py-2.5 px-3">kVA</th>
                <th className="py-2.5 px-3">Peak Load</th>
                <th className="py-2.5 px-3">Breakdowns</th>
                <th className="py-2.5 px-3">Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.top_risk_transformers.map((t) => (
                <tr key={t.transformer_id}>
                  <td className="py-2.5 px-4 font-bold text-navy">{t.transformer_id}</td>
                  <td className="py-2.5 px-3">{t.district}</td>
                  <td className="py-2.5 px-3 text-slate-600">{t.location}</td>
                  <td className="py-2.5 px-3">{t.capacity_kva}</td>
                  <td className="py-2.5 px-3">{t.peak_loading_pct.toFixed(1)}%</td>
                  <td className="py-2.5 px-3">{t.historical_breakdown_count}</td>
                  <td className="py-2.5 px-3"><RiskBadge category={t.risk_category} score={t.risk_score} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
