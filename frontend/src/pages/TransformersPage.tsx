import React, { useCallback, useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowUpDown,
  Download,
  Edit3,
  Eye,
  Plus,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import type { Transformer } from '../types'
import {
  Card,
  DemoBanner,
  EmptyState,
  LoadingState,
  PageHeader,
  RiskBadge,
  SourceBadge,
} from '../components/ui'

interface ListResponse {
  total: number
  page: number
  page_size: number
  total_pages: number
  districts: string[]
  items: Transformer[]
}

const EMPTY_FORM = {
  transformer_id: '',
  district: 'Khordha',
  location: '',
  zone_type: 'Urban' as 'Urban' | 'Rural' | 'Semi-Urban',
  feeder_code: 'FDR-01',
  capacity_kva: 100,
  install_year: 2018,
  peak_loading_pct: 72,
  avg_loading_pct: 52,
  temperature_c: 68 as number | '',
  historical_breakdown_count: 0,
  preventive_maintenance_count: 2,
  corrective_maintenance_count: 0,
  last_maintenance_date: '2026-09-15',
  work_notes: '',
}

export function TransformersPage() {
  const navigate = useNavigate()
  const { notify } = useToast()
  const [searchParams, setSearchParams] = useSearchParams()

  const [data, setData] = useState<ListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState(searchParams.get('search') || '')
  const [district, setDistrict] = useState('')
  const [riskFilter, setRiskFilter] = useState(searchParams.get('risk') || '')
  const [sortBy, setSortBy] = useState('risk_score')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [page, setPage] = useState(1)

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<Transformer | null>(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Transformer | null>(null)

  const fetchList = useCallback(async () => {
    setLoading(true)
    try {
      const qs = new URLSearchParams({
        page: String(page),
        page_size: '15',
        sort_by: sortBy,
        sort_dir: sortDir,
      })
      if (search.trim()) qs.set('search', search.trim())
      if (district) qs.set('district', district)
      if (riskFilter) qs.set('risk_category', riskFilter)
      const res = await api.get<ListResponse>(`/api/transformers?${qs.toString()}`)
      setData(res)
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to load transformers.', 'error')
    } finally {
      setLoading(false)
    }
  }, [page, sortBy, sortDir, search, district, riskFilter, notify])

  useEffect(() => {
    fetchList()
  }, [fetchList])

  const openAdd = () => {
    setEditing(null)
    setForm(EMPTY_FORM)
    setModalOpen(true)
  }

  const openEdit = (t: Transformer) => {
    setEditing(t)
    setForm({
      transformer_id: t.transformer_id,
      district: t.district,
      location: t.location,
      zone_type: t.zone_type,
      feeder_code: t.feeder_code,
      capacity_kva: t.capacity_kva,
      install_year: t.install_year,
      peak_loading_pct: t.peak_loading_pct,
      avg_loading_pct: t.avg_loading_pct,
      temperature_c: t.temperature_c ?? '',
      historical_breakdown_count: t.historical_breakdown_count,
      preventive_maintenance_count: t.preventive_maintenance_count,
      corrective_maintenance_count: t.corrective_maintenance_count,
      last_maintenance_date: t.last_maintenance_date || '',
      work_notes: t.work_notes || '',
    })
    setModalOpen(true)
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    const payload = {
      ...form,
      capacity_kva: Number(form.capacity_kva),
      install_year: Number(form.install_year),
      peak_loading_pct: Number(form.peak_loading_pct),
      avg_loading_pct: Number(form.avg_loading_pct),
      temperature_c: form.temperature_c === '' ? null : Number(form.temperature_c),
      historical_breakdown_count: Number(form.historical_breakdown_count),
      preventive_maintenance_count: Number(form.preventive_maintenance_count),
      corrective_maintenance_count: Number(form.corrective_maintenance_count),
      last_maintenance_date: form.last_maintenance_date || null,
    }
    try {
      if (editing) {
        const { transformer_id: _, ...updateBody } = payload
        await api.put(`/api/transformers/${editing.transformer_id}`, updateBody)
        notify(`Updated ${editing.transformer_id}.`, 'success')
      } else {
        await api.post('/api/transformers', payload)
        notify(`Added transformer ${payload.transformer_id.toUpperCase()}.`, 'success')
      }
      setModalOpen(false)
      fetchList()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Save failed.', 'error')
    } finally {
      setSaving(false)
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      await api.del(`/api/transformers/${deleteTarget.transformer_id}`)
      notify(`Deleted ${deleteTarget.transformer_id}.`, 'success')
      setDeleteTarget(null)
      fetchList()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Delete failed.', 'error')
    }
  }

  const handleExportCsv = async () => {
    try {
      const qs = new URLSearchParams({ format: 'csv' })
      if (district) qs.set('district', district)
      if (riskFilter) qs.set('risk_category', riskFilter)
      await api.download(`/api/reports/export?${qs.toString()}`, 'transformerguard_assets.csv')
      notify('Exported transformer registry CSV.', 'success')
    } catch (err) {
      notify(err instanceof Error ? err.message : 'CSV export failed.', 'error')
    }
  }

  const toggleSort = (col: string) => {
    if (sortBy === col) setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'))
    else {
      setSortBy(col)
      setSortDir('desc')
    }
    setPage(1)
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Transformer Management"
        subtitle={
          data
            ? `Showing ${data.items.length} of ${data.total} monitored distribution transformers`
            : 'Searchable asset registry with risk classification & CRUD operations'
        }
        actions={
          <>
            <button
              onClick={handleExportCsv}
              className="inline-flex items-center gap-2 rounded-xl bg-white hover:bg-slate-50 text-navy border border-slate-200 px-3.5 py-2 text-xs font-semibold transition"
            >
              <Download className="h-4 w-4" /> Export CSV
            </button>
            <button
              onClick={openAdd}
              className="inline-flex items-center gap-2 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold transition shadow-sm"
            >
              <Plus className="h-4 w-4" /> Add Transformer
            </button>
          </>
        }
      />

      <DemoBanner />

      {/* Filter Bar */}
      <Card className="p-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="relative md:col-span-2">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              placeholder="Search Transformer ID, location, feeder..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-electric/30"
            />
          </div>
          <select
            value={district}
            onChange={(e) => {
              setDistrict(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-electric/30"
          >
            <option value="">All Districts</option>
            {data?.districts.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
          <select
            value={riskFilter}
            onChange={(e) => {
              const v = e.target.value
              setRiskFilter(v)
              setPage(1)
              if (v) setSearchParams({ risk: v })
              else setSearchParams({})
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-electric/30"
          >
            <option value="">All Risk Categories</option>
            <option value="High">High Risk (70–100)</option>
            <option value="Medium">Medium Risk (40–69)</option>
            <option value="Low">Low Risk (0–39)</option>
          </select>
        </div>
      </Card>

      {/* Table */}
      <Card className="overflow-hidden">
        {loading ? (
          <LoadingState label="Loading transformer registry..." />
        ) : !data || data.items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Search}
              title="No matching transformers found"
              description="Try clearing your search or risk/district filters, or add a new distribution transformer."
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider font-semibold">
                    <th className="py-3 px-4 cursor-pointer" onClick={() => toggleSort('transformer_id')}>
                      <span className="inline-flex items-center gap-1">ID <ArrowUpDown className="h-3 w-3" /></span>
                    </th>
                    <th className="py-3 px-3">District</th>
                    <th className="py-3 px-3">Location</th>
                    <th className="py-3 px-3 cursor-pointer" onClick={() => toggleSort('capacity_kva')}>
                      <span className="inline-flex items-center gap-1">kVA <ArrowUpDown className="h-3 w-3" /></span>
                    </th>
                    <th className="py-3 px-3 cursor-pointer" onClick={() => toggleSort('peak_loading_pct')}>
                      <span className="inline-flex items-center gap-1">Peak Load <ArrowUpDown className="h-3 w-3" /></span>
                    </th>
                    <th className="py-3 px-3">Temp (°C)</th>
                    <th className="py-3 px-3 cursor-pointer" onClick={() => toggleSort('historical_breakdown_count')}>
                      <span className="inline-flex items-center gap-1">Breakdowns <ArrowUpDown className="h-3 w-3" /></span>
                    </th>
                    <th className="py-3 px-3 cursor-pointer" onClick={() => toggleSort('last_maintenance_date')}>
                      <span className="inline-flex items-center gap-1">Last Maint <ArrowUpDown className="h-3 w-3" /></span>
                    </th>
                    <th className="py-3 px-3 cursor-pointer" onClick={() => toggleSort('risk_score')}>
                      <span className="inline-flex items-center gap-1">Risk Score <ArrowUpDown className="h-3 w-3" /></span>
                    </th>
                    <th className="py-3 px-3">Source</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((t) => (
                    <tr key={t.id} className="hover:bg-blue-50/40 transition">
                      <td className="py-3 px-4">
                        <button
                          onClick={() => navigate(`/risk-analysis/${t.transformer_id}`)}
                          className="font-bold text-electric hover:underline"
                        >
                          {t.transformer_id}
                        </button>
                      </td>
                      <td className="py-3 px-3 font-medium text-slate-700">{t.district}</td>
                      <td className="py-3 px-3 text-slate-600 max-w-[200px] truncate">{t.location}</td>
                      <td className="py-3 px-3 text-slate-700">{t.capacity_kva}</td>
                      <td className="py-3 px-3">
                        <span className={t.peak_loading_pct >= 100 ? 'font-bold text-red-600' : 'text-slate-700'}>
                          {t.peak_loading_pct.toFixed(1)}%
                        </span>
                      </td>
                      <td className="py-3 px-3 text-slate-600">
                        {t.temperature_c !== null ? `${t.temperature_c.toFixed(1)}°` : 'N/A'}
                      </td>
                      <td className="py-3 px-3 font-semibold text-slate-700">{t.historical_breakdown_count}</td>
                      <td className="py-3 px-3 text-slate-600">{t.last_maintenance_date || '—'}</td>
                      <td className="py-3 px-3">
                        <RiskBadge category={t.risk_category} score={t.risk_score} />
                      </td>
                      <td className="py-3 px-3">
                        <SourceBadge source={t.score_source} isSynthetic={t.is_synthetic} />
                      </td>
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={() => navigate(`/risk-analysis/${t.transformer_id}`)}
                            className="p-1.5 rounded-lg text-slate-500 hover:text-electric hover:bg-blue-50"
                            title="View profile"
                          >
                            <Eye className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => openEdit(t)}
                            className="p-1.5 rounded-lg text-slate-500 hover:text-[#2563EB] hover:bg-blue-50"
                            title="Edit"
                          >
                            <Edit3 className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => setDeleteTarget(t)}
                            className="p-1.5 rounded-lg text-slate-500 hover:text-red-600 hover:bg-red-50"
                            title="Delete"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            <div className="flex items-center justify-between px-4 py-3 border-t border-slate-200 bg-slate-50/70 text-xs text-slate-600">
              <span>
                Page <strong>{data.page}</strong> of <strong>{data.total_pages}</strong> ({data.total} total)
              </span>
              <div className="flex items-center gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-semibold disabled:opacity-40 hover:bg-slate-100"
                >
                  Previous
                </button>
                <button
                  disabled={page >= data.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-semibold disabled:opacity-40 hover:bg-slate-100"
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </Card>

      {/* Add/Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-navy">
                {editing ? `Edit ${editing.transformer_id}` : 'Add Distribution Transformer'}
              </h2>
              <button onClick={() => setModalOpen(false)} className="p-1.5 rounded-lg hover:bg-slate-100">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSave} className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Transformer ID *</label>
                <input
                  required
                  disabled={!!editing}
                  value={form.transformer_id}
                  onChange={(e) => setForm({ ...form, transformer_id: e.target.value })}
                  placeholder="TFR-330"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 disabled:bg-slate-100"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">District *</label>
                <input
                  required
                  value={form.district}
                  onChange={(e) => setForm({ ...form, district: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Location *</label>
                <input
                  required
                  value={form.location}
                  onChange={(e) => setForm({ ...form, location: e.target.value })}
                  placeholder="Bhubaneswar Unit-6 Feeder"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Zone Type</label>
                <select
                  value={form.zone_type}
                  onChange={(e) => setForm({ ...form, zone_type: e.target.value as 'Urban' | 'Rural' | 'Semi-Urban' })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                >
                  <option value="Urban">Urban</option>
                  <option value="Rural">Rural</option>
                  <option value="Semi-Urban">Semi-Urban</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Capacity (kVA) *</label>
                <input
                  type="number"
                  required
                  min={1}
                  value={form.capacity_kva}
                  onChange={(e) => setForm({ ...form, capacity_kva: Number(e.target.value) })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Peak Loading (%)</label>
                <input
                  type="number"
                  step="0.1"
                  value={form.peak_loading_pct}
                  onChange={(e) => setForm({ ...form, peak_loading_pct: Number(e.target.value) })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Temperature (°C)</label>
                <input
                  type="number"
                  step="0.1"
                  value={form.temperature_c}
                  onChange={(e) => setForm({ ...form, temperature_c: e.target.value === '' ? '' : Number(e.target.value) })}
                  placeholder="Optional"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Historical Breakdowns</label>
                <input
                  type="number"
                  min={0}
                  value={form.historical_breakdown_count}
                  onChange={(e) => setForm({ ...form, historical_breakdown_count: Number(e.target.value) })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Last Maintenance Date</label>
                <input
                  type="date"
                  value={form.last_maintenance_date}
                  onChange={(e) => setForm({ ...form, last_maintenance_date: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Work Notes</label>
                <textarea
                  rows={2}
                  value={form.work_notes}
                  onChange={(e) => setForm({ ...form, work_notes: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-xl bg-electric hover:bg-electric-hover text-white px-5 py-2 text-xs font-semibold disabled:opacity-60"
                >
                  {saving ? 'Saving...' : editing ? 'Save Changes' : 'Add Transformer'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 max-w-sm w-full p-6">
            <h3 className="text-base font-bold text-navy">Delete {deleteTarget.transformer_id}?</h3>
            <p className="text-xs text-slate-600 mt-2">
              This will permanently remove <strong>{deleteTarget.transformer_id}</strong> ({deleteTarget.district}) and its associated loading, breakdown, alert, and maintenance records from SQLite.
            </p>
            <div className="flex justify-end gap-2 mt-5">
              <button
                onClick={() => setDeleteTarget(null)}
                className="rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                onClick={confirmDelete}
                className="rounded-xl bg-red-600 hover:bg-red-700 text-white px-3.5 py-2 text-xs font-semibold"
              >
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
