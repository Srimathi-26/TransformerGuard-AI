import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Calendar,
  CalendarPlus,
  Edit3,
  List,
  Search,
  X,
} from 'lucide-react'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import type { MaintenanceItem, Technician } from '../types'
import {
  Card,
  DemoBanner,
  LoadingState,
  PageHeader,
  RiskBadge,
  StatusBadge,
} from '../components/ui'

interface MaintenanceResponse {
  counts: { scheduled: number; in_progress: number; completed: number; delayed: number; overdue: number }
  items: MaintenanceItem[]
}

export function MaintenancePage() {
  const { notify } = useToast()
  const [searchParams] = useSearchParams()

  const [data, setData] = useState<MaintenanceResponse | null>(null)
  const [technicians, setTechnicians] = useState<Technician[]>([])
  const [loading, setLoading] = useState(true)
  const [view, setView] = useState<'table' | 'calendar'>('table')
  const [statusFilter, setStatusFilter] = useState('')
  const [search, setSearch] = useState('')

  const [createOpen, setCreateOpen] = useState(Boolean(searchParams.get('transformer')))
  const [editItem, setEditItem] = useState<MaintenanceItem | null>(null)

  const [form, setForm] = useState({
    transformer_id: searchParams.get('transformer') || 'TFR-001',
    technician_id: '' as string | number,
    maintenance_type: 'Preventive',
    priority: 'High',
    scheduled_date: '2026-12-28',
    description: 'Thermal scan, oil BDV sampling, and bushing inspection.',
    notes: '',
  })

  const [editForm, setEditForm] = useState({
    status: 'Scheduled',
    technician_id: '' as string | number,
    scheduled_date: '',
    inspection_results: '',
    notes: '',
  })

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const qs = new URLSearchParams()
      if (statusFilter) qs.set('status', statusFilter)
      if (search.trim()) qs.set('search', search.trim())
      const [m, techs] = await Promise.all([
        api.get<MaintenanceResponse>(`/api/maintenance?${qs.toString()}`),
        api.get<Technician[]>('/api/technicians'),
      ])
      setData(m)
      setTechnicians(techs)
      if (!form.technician_id && techs.length > 0) {
        setForm((f) => ({ ...f, technician_id: techs[0].id }))
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed loading maintenance.', 'error')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, search, notify])

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api.post('/api/maintenance', {
        ...form,
        technician_id: form.technician_id ? Number(form.technician_id) : null,
      })
      notify(`Scheduled inspection for ${form.transformer_id.toUpperCase()}.`, 'success')
      setCreateOpen(false)
      loadData()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Scheduling failed.', 'error')
    }
  }

  const openEdit = (item: MaintenanceItem) => {
    setEditItem(item)
    setEditForm({
      status: item.status,
      technician_id: item.technician_id ?? '',
      scheduled_date: item.scheduled_date,
      inspection_results: item.inspection_results || '',
      notes: item.notes || '',
    })
  }

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editItem) return
    try {
      await api.put(`/api/maintenance/${editItem.id}`, {
        status: editForm.status,
        technician_id: editForm.technician_id ? Number(editForm.technician_id) : null,
        scheduled_date: editForm.scheduled_date || null,
        inspection_results: editForm.inspection_results || null,
        notes: editForm.notes || null,
      })
      notify(`Updated ${editItem.maintenance_code} (${editForm.status}).`, 'success')
      setEditItem(null)
      loadData()
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Update failed.', 'error')
    }
  }

  // Group events by date for simple clean calendar view
  const calendarGroups = useMemo(() => {
    if (!data) return []
    const map: Record<string, MaintenanceItem[]> = {}
    data.items.forEach((m) => {
      if (!map[m.scheduled_date]) map[m.scheduled_date] = []
      map[m.scheduled_date].push(m)
    })
    return Object.entries(map).sort(([a], [b]) => a.localeCompare(b))
  }, [data])

  return (
    <div className="space-y-5">
      <PageHeader
        title="Preventive Maintenance"
        subtitle="Schedule inspections, assign field technicians, track overdue orders, and log inspection outcomes."
        actions={
          <>
            <div className="inline-flex rounded-xl border border-slate-200 bg-white p-0.5">
              <button
                onClick={() => setView('table')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  view === 'table' ? 'bg-navy text-white' : 'text-slate-600'
                }`}
              >
                <List className="h-3.5 w-3.5" /> Table
              </button>
              <button
                onClick={() => setView('calendar')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  view === 'calendar' ? 'bg-navy text-white' : 'text-slate-600'
                }`}
              >
                <Calendar className="h-3.5 w-3.5" /> Calendar
              </button>
            </div>
            <button
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold shadow-sm"
            >
              <CalendarPlus className="h-4 w-4" /> Schedule Inspection
            </button>
          </>
        }
      />

      <DemoBanner />

      {data && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
          {[
            { label: 'Scheduled', val: data.counts.scheduled, color: 'text-blue-600' },
            { label: 'In Progress', val: data.counts.in_progress, color: 'text-[#7C3AED]' },
            { label: 'Completed', val: data.counts.completed, color: 'text-emerald-600' },
            { label: 'Delayed', val: data.counts.delayed, color: 'text-red-600' },
            { label: 'Overdue', val: data.counts.overdue, color: 'text-rose-700' },
          ].map((c) => (
            <Card key={c.label} className="p-4">
              <div className={`text-2xl font-bold ${c.color}`}>{c.val}</div>
              <div className="text-xs font-semibold text-slate-600 mt-0.5">{c.label}</div>
            </Card>
          ))}
        </div>
      )}

      <Card className="p-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="relative md:col-span-2">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search order ID, transformer ID, district, description..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-sm"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="Scheduled">Scheduled</option>
            <option value="In Progress">In Progress</option>
            <option value="Completed">Completed</option>
            <option value="Delayed">Delayed</option>
          </select>
        </div>
      </Card>

      {loading ? (
        <LoadingState label="Loading maintenance schedule..." />
      ) : view === 'table' ? (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase font-semibold">
                <tr>
                  <th className="py-3 px-4">Order ID</th>
                  <th className="py-3 px-3">Transformer</th>
                  <th className="py-3 px-3">District</th>
                  <th className="py-3 px-3">Technician</th>
                  <th className="py-3 px-3">Priority</th>
                  <th className="py-3 px-3">Scheduled</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 px-3">Description</th>
                  <th className="py-3 px-4 text-right">Update</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data?.items.map((m) => (
                  <tr key={m.id} className="hover:bg-slate-50 transition">
                    <td className="py-3 px-4 font-mono font-bold text-slate-600">{m.maintenance_code}</td>
                    <td className="py-3 px-3 font-bold text-electric">{m.transformer_id}</td>
                    <td className="py-3 px-3 text-slate-700">{m.district}</td>
                    <td className="py-3 px-3 text-slate-700">{m.technician_name || 'Unassigned'}</td>
                    <td className="py-3 px-3">
                      <RiskBadge category={m.priority} />
                    </td>
                    <td className="py-3 px-3 text-slate-600">{m.scheduled_date}</td>
                    <td className="py-3 px-3">
                      <StatusBadge status={m.status} />
                    </td>
                    <td className="py-3 px-3 text-slate-600 max-w-[260px] truncate">{m.description}</td>
                    <td className="py-3 px-4 text-right">
                      <button
                        onClick={() => openEdit(m)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 px-2.5 py-1 text-xs font-semibold text-navy"
                      >
                        <Edit3 className="h-3.5 w-3.5" /> Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {calendarGroups.map(([dateKey, items]) => (
            <Card key={dateKey} className="p-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
                <span className="text-sm font-bold text-navy">{dateKey}</span>
                <span className="text-[11px] font-semibold bg-slate-100 px-2 py-0.5 rounded-full text-slate-600">
                  {items.length} task{items.length > 1 ? 's' : ''}
                </span>
              </div>
              <div className="space-y-2">
                {items.map((m) => (
                  <button
                    key={m.id}
                    onClick={() => openEdit(m)}
                    className="w-full text-left rounded-xl border border-slate-200 p-2.5 hover:bg-blue-50/50 transition text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-electric">{m.transformer_id}</span>
                      <StatusBadge status={m.status} />
                    </div>
                    <p className="text-slate-600 mt-1 line-clamp-2">{m.description}</p>
                    <p className="text-[11px] text-slate-400 mt-1">{m.technician_name || 'Unassigned'}</p>
                  </button>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Schedule Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-lg p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-navy">Schedule Transformer Inspection</h2>
              <button onClick={() => setCreateOpen(false)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3.5 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Transformer ID *</label>
                  <input
                    required
                    value={form.transformer_id}
                    onChange={(e) => setForm({ ...form, transformer_id: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Scheduled Date *</label>
                  <input
                    type="date"
                    required
                    value={form.scheduled_date}
                    onChange={(e) => setForm({ ...form, scheduled_date: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Assign Technician</label>
                  <select
                    value={form.technician_id}
                    onChange={(e) => setForm({ ...form, technician_id: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  >
                    <option value="">Unassigned</option>
                    {technicians.map((t) => (
                      <option key={t.id} value={t.id}>{t.name} ({t.district})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Priority</label>
                  <select
                    value={form.priority}
                    onChange={(e) => setForm({ ...form, priority: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  >
                    <option value="Critical">Critical</option>
                    <option value="High">High</option>
                    <option value="Medium">Medium</option>
                    <option value="Low">Low</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Maintenance Type</label>
                <select
                  value={form.maintenance_type}
                  onChange={(e) => setForm({ ...form, maintenance_type: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                >
                  <option value="Preventive">Preventive</option>
                  <option value="Inspection">Inspection</option>
                  <option value="Corrective">Corrective</option>
                  <option value="Emergency">Emergency</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Description *</label>
                <textarea
                  rows={2}
                  required
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setCreateOpen(false)} className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold">
                  Cancel
                </button>
                <button type="submit" className="rounded-xl bg-electric hover:bg-electric-hover text-white px-5 py-2 text-xs font-semibold">
                  Save Schedule
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Update Modal */}
      {editItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-lg p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-navy">
                Update {editItem.maintenance_code} ({editItem.transformer_id})
              </h2>
              <button onClick={() => setEditItem(null)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleUpdate} className="space-y-3.5 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Status</label>
                  <select
                    value={editForm.status}
                    onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  >
                    <option value="Scheduled">Scheduled</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Completed">Completed</option>
                    <option value="Delayed">Delayed</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Technician</label>
                  <select
                    value={editForm.technician_id}
                    onChange={(e) => setEditForm({ ...editForm, technician_id: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  >
                    <option value="">Unassigned</option>
                    {technicians.map((t) => (
                      <option key={t.id} value={t.id}>{t.name}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Scheduled Date</label>
                <input
                  type="date"
                  value={editForm.scheduled_date}
                  onChange={(e) => setEditForm({ ...editForm, scheduled_date: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Inspection Results</label>
                <textarea
                  rows={2}
                  value={editForm.inspection_results}
                  onChange={(e) => setEditForm({ ...editForm, inspection_results: e.target.value })}
                  placeholder="e.g., Oil BDV tested at 52 kV, connectors tightened..."
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Maintenance Notes</label>
                <textarea
                  rows={2}
                  value={editForm.notes}
                  onChange={(e) => setEditForm({ ...editForm, notes: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setEditItem(null)} className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold">
                  Cancel
                </button>
                <button type="submit" className="rounded-xl bg-electric hover:bg-electric-hover text-white px-5 py-2 text-xs font-semibold">
                  Update Record
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
