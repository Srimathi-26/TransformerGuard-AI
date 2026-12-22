import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  Plug,
  RefreshCw,
  Search,
  Table2,
  Upload,
} from 'lucide-react'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import type { DatasetColumnInfo, DatasetStatus } from '../types'
import {
  Card,
  EmptyState,
  LoadingState,
  PageHeader,
  StatusBadge,
} from '../components/ui'

interface PartitionStats {
  partition: string
  row_count: number
  column_count: number
  duplicate_count: number
  missing_cells: number
  missing_pct: number
  numeric_column_count: number
  categorical_column_count: number
  columns: DatasetColumnInfo[]
}

interface PreviewResponse {
  columns: string[]
  available_columns: string[]
  total_rows: number
  filtered_rows: number
  rows: Record<string, unknown>[]
}

export function DatasetsPage() {
  const { notify } = useToast()

  const [status, setStatus] = useState<DatasetStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState<string | null>(null)

  const [activeTab, setActiveTab] = useState<'/train/' | '/test/'>('/train/')
  const [activeDatasetId, setActiveDatasetId] = useState<number | null>(null)
  const [stats, setStats] = useState<PartitionStats | null>(null)
  const [preview, setPreview] = useState<PreviewResponse | null>(null)
  const [previewSearch, setPreviewSearch] = useState('')
  const [selectedCols, setSelectedCols] = useState<string[]>([])

  const refreshStatus = useCallback(async () => {
    setLoading(true)
    try {
      const s = await api.get<DatasetStatus>('/api/dataset/status')
      setStatus(s)
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed loading dataset status.', 'error')
    } finally {
      setLoading(false)
    }
  }, [notify])

  useEffect(() => {
    refreshStatus()
  }, [refreshStatus])

  const handleConnect = async (refresh = false) => {
    setBusy('connect')
    try {
      const res = await api.post<DatasetStatus & { error_type?: string }>('/api/dataset/connect', {
        refresh,
      })
      setStatus(res)
      if (res.error_type === 'NOT_CONFIGURED' || !res.configured) {
        notify(res.message, 'info')
      } else {
        notify('Connected to remote Parquet manifest.', 'success')
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Remote manifest connection failed.', 'error')
      await refreshStatus()
    } finally {
      setBusy(null)
    }
  }

  const handleLoadPartition = async (part: '/train/' | '/test/', refresh = false) => {
    setBusy(part)
    const ep = part === '/train/' ? '/api/dataset/load/train' : '/api/dataset/load/test'
    try {
      await api.post(ep, { refresh })
      notify(`Loaded partition ${part} successfully.`, 'success')
      setActiveTab(part)
      setActiveDatasetId(null)
      await refreshStatus()
      await inspectActive(part, null)
    } catch (err) {
      notify(err instanceof Error ? err.message : `Failed to load ${part}.`, 'error')
    } finally {
      setBusy(null)
    }
  }

  const inspectActive = async (part: '/train/' | '/test/', datasetId: number | null, search = '') => {
    try {
      const qs = new URLSearchParams({ partition: part })
      if (datasetId !== null) qs.set('dataset_id', String(datasetId))
      const [st, pv] = await Promise.all([
        api.get<PartitionStats>(`/api/dataset/statistics?${qs.toString()}`),
        api.get<PreviewResponse>(
          `/api/dataset/preview?${qs.toString()}&limit=20&search=${encodeURIComponent(search)}`
        ),
      ])
      setStats(st)
      setPreview(pv)
      setSelectedCols(pv.columns.slice(0, 12))
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Unable to inspect dataset.', 'error')
    }
  }

  const handleUploadCsv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setBusy('upload')
    const fd = new FormData()
    fd.append('file', file)
    try {
      const res = await api.post<{ id: number; filename: string; row_count: number }>(
        '/api/dataset/upload',
        fd
      )
      notify(`Uploaded ${res.filename} (${res.row_count} rows).`, 'success')
      setActiveDatasetId(res.id)
      await refreshStatus()
      await inspectActive('/train/', res.id)
    } catch (err) {
      notify(err instanceof Error ? err.message : 'CSV upload failed.', 'error')
    } finally {
      setBusy(null)
      e.target.value = ''
    }
  }

  if (loading || !status) return <LoadingState label="Checking remote dataset status..." />

  const visibleCols = preview ? preview.available_columns.filter((c) => selectedCols.includes(c)) : []

  return (
    <div className="space-y-5">
      <PageHeader
        title="Dataset Management"
        subtitle="Remote HTTPS Parquet manifest integration (/train/ & /test/) with schema inspection, statistics, and safe CSV upload."
        actions={
          <>
            <button
              onClick={() => handleConnect(false)}
              disabled={busy !== null}
              className="inline-flex items-center gap-2 rounded-xl bg-electric hover:bg-electric-hover text-white px-3.5 py-2 text-xs font-semibold shadow-sm disabled:opacity-60"
            >
              <Plug className="h-4 w-4" />
              {busy === 'connect' ? 'Connecting...' : 'Connect Dataset'}
            </button>
            <button
              onClick={() => handleConnect(true)}
              disabled={busy !== null || !status.configured}
              className="inline-flex items-center gap-2 rounded-xl bg-white hover:bg-slate-50 text-navy border border-slate-200 px-3.5 py-2 text-xs font-semibold disabled:opacity-50"
            >
              <RefreshCw className={`h-4 w-4 ${busy === 'connect' ? 'animate-spin' : ''}`} />
              Refresh Dataset
            </button>
            <label className="inline-flex items-center gap-2 rounded-xl bg-navy hover:bg-navy-light text-white px-3.5 py-2 text-xs font-semibold cursor-pointer transition">
              <Upload className="h-4 w-4" />
              {busy === 'upload' ? 'Uploading...' : 'Upload CSV'}
              <input type="file" accept=".csv" className="hidden" onChange={handleUploadCsv} />
            </label>
          </>
        }
      />

      {/* Remote Connection Card */}
      <Card className="p-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div
              className={`h-11 w-11 rounded-2xl flex items-center justify-center shrink-0 ${
                status.connected
                  ? 'bg-emerald-50 text-emerald-600'
                  : status.configured
                  ? 'bg-blue-50 text-electric'
                  : 'bg-slate-100 text-slate-600'
              }`}
            >
              {status.connected ? (
                <CheckCircle2 className="h-6 w-6" />
              ) : (
                <AlertCircle className="h-6 w-6" />
              )}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-bold text-navy">Remote Parquet Manifest Connection</h2>
                <StatusBadge status={status.status} />
              </div>
              <p className="text-xs text-slate-600 mt-1 max-w-2xl">{status.message}</p>
              {!status.configured && (
                <p className="text-[11px] font-mono text-slate-700 bg-slate-100 border border-slate-200 rounded-lg px-2.5 py-1 mt-2 inline-block">
                  backend/.env → MANIFEST_URL=https://your-secure-manifest-endpoint
                </p>
              )}
              {status.last_connected_at && (
                <p className="text-[11px] text-slate-400 mt-1">
                  Last connected: {new Date(status.last_connected_at).toLocaleString()} • {status.total_parquet_files} Parquet file(s) listed
                </p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[11px] text-slate-500 bg-slate-100 rounded-lg px-2.5 py-1 font-medium">
              URL hidden on backend
            </span>
          </div>
        </div>
      </Card>

      {/* Partitions Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {(['/train/', '/test/'] as const).map((part) => {
          const info = status.partitions[part]
          const isTrain = part === '/train/'
          return (
            <Card key={part} className="p-5">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Database className="h-5 w-5 text-electric" />
                  <h3 className="text-sm font-bold text-navy">
                    {isTrain ? 'Training Dataset' : 'Testing Dataset'}{' '}
                    <span className="font-mono text-xs text-slate-500">({part})</span>
                  </h3>
                </div>
                <StatusBadge status={info.loaded ? 'Connected' : info.file_count > 0 ? 'Ready' : 'Not Configured'} />
              </div>
              <div className="grid grid-cols-3 gap-3 text-center my-4">
                <div className="rounded-xl bg-slate-50 p-3">
                  <div className="text-lg font-bold text-navy">{info.file_count}</div>
                  <div className="text-[11px] text-slate-500">Parquet Files</div>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <div className="text-lg font-bold text-navy">{info.row_count.toLocaleString()}</div>
                  <div className="text-[11px] text-slate-500">Loaded Rows</div>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <div className="text-lg font-bold text-navy">{info.column_count}</div>
                  <div className="text-[11px] text-slate-500">Columns</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => handleLoadPartition(part, false)}
                  disabled={busy !== null || !status.configured}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-electric hover:bg-electric-hover text-white px-3 py-1.5 text-xs font-semibold disabled:opacity-50"
                >
                  {busy === part ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Table2 className="h-3.5 w-3.5" />}
                  Load {isTrain ? 'Training' : 'Testing'}
                </button>
                <button
                  onClick={() => {
                    setActiveTab(part)
                    setActiveDatasetId(null)
                    inspectActive(part, null)
                  }}
                  disabled={!info.loaded}
                  className="rounded-xl border border-slate-300 bg-white hover:bg-slate-50 px-3 py-1.5 text-xs font-semibold text-navy disabled:opacity-40"
                >
                  Preview & Schema
                </button>
              </div>
            </Card>
          )
        })}
      </div>

      {/* Uploaded Local CSVs */}
      {status.uploaded_datasets && status.uploaded_datasets.length > 0 && (
        <Card className="p-5">
          <h3 className="text-sm font-bold text-navy mb-3 flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-electric" /> Uploaded Local CSV Datasets
          </h3>
          <div className="flex flex-wrap gap-2">
            {status.uploaded_datasets.map((u) => (
              <button
                key={u.id}
                onClick={() => {
                  setActiveDatasetId(u.id)
                  inspectActive('/train/', u.id)
                }}
                className={`rounded-xl border px-3 py-2 text-xs font-medium transition ${
                  activeDatasetId === u.id
                    ? 'bg-electric text-white border-electric'
                    : 'bg-slate-50 text-navy border-slate-200 hover:bg-slate-100'
                }`}
              >
                {u.filename} ({u.row_count} × {u.column_count})
              </button>
            ))}
          </div>
        </Card>
      )}

      {/* Statistics, Schema & Preview */}
      {stats && preview ? (
        <div className="space-y-5">
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
            {[
              { label: 'Total Records', val: stats.row_count.toLocaleString() },
              { label: 'Columns', val: stats.column_count },
              { label: 'Numeric Cols', val: stats.numeric_column_count },
              { label: 'Categorical Cols', val: stats.categorical_column_count },
              { label: 'Missing Values', val: `${stats.missing_pct}%` },
            ].map((s) => (
              <Card key={s.label} className="p-4">
                <div className="text-xl font-bold text-navy">{s.val}</div>
                <div className="text-[11px] font-semibold text-slate-500 mt-0.5">{s.label}</div>
              </Card>
            ))}
          </div>

          <Card className="p-5">
            <h3 className="text-sm font-bold text-navy mb-3">
              Schema & Statistical Summary ({activeDatasetId ? 'Uploaded CSV' : activeTab}) — Duplicates: {stats.duplicate_count}
            </h3>
            <div className="overflow-x-auto max-h-72">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 sticky top-0 text-slate-600 uppercase font-semibold">
                  <tr>
                    <th className="py-2.5 px-3">Column</th>
                    <th className="py-2.5 px-3">Type</th>
                    <th className="py-2.5 px-3">Kind</th>
                    <th className="py-2.5 px-3">Missing</th>
                    <th className="py-2.5 px-3">Unique</th>
                    <th className="py-2.5 px-3">Summary</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {stats.columns.map((c) => (
                    <tr key={c.name}>
                      <td className="py-2 px-3 font-mono font-semibold text-navy">{c.name}</td>
                      <td className="py-2 px-3 text-slate-500">{c.dtype}</td>
                      <td className="py-2 px-3 capitalize text-slate-700">{c.kind}</td>
                      <td className="py-2 px-3 text-slate-600">{c.missing_count} ({c.missing_pct}%)</td>
                      <td className="py-2 px-3 text-slate-700">{c.unique_count}</td>
                      <td className="py-2 px-3 text-slate-500 font-mono">
                        {c.summary
                          ? `min=${c.summary.min}, mean=${c.summary.mean}, max=${c.summary.max}`
                          : c.top_values
                          ? Object.entries(c.top_values).slice(0, 2).map(([k, v]) => `${k}(${v})`).join(', ')
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card className="p-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
              <h3 className="text-sm font-bold text-navy">Data Preview (First 20 Records)</h3>
              <div className="flex items-center gap-2">
                <div className="relative">
                  <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    value={previewSearch}
                    onChange={(e) => setPreviewSearch(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && inspectActive(activeTab, activeDatasetId, previewSearch)}
                    placeholder="Filter rows & press Enter"
                    className="rounded-lg border border-slate-200 bg-slate-50 pl-8 pr-3 py-1.5 text-xs"
                  />
                </div>
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5 mb-3">
              {preview.available_columns.map((col) => {
                const active = selectedCols.includes(col)
                return (
                  <button
                    key={col}
                    onClick={() =>
                      setSelectedCols((prev) =>
                        prev.includes(col)
                          ? prev.length > 1
                            ? prev.filter((c) => c !== col)
                            : prev
                          : [...prev, col]
                      )
                    }
                    className={`rounded-md px-2 py-0.5 text-[10px] font-mono border transition ${
                      active
                        ? 'bg-electric/10 text-electric border-electric/30 font-semibold'
                        : 'bg-slate-50 text-slate-400 border-slate-200'
                    }`}
                  >
                    {col}
                  </button>
                )
              })}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead className="bg-slate-50 border-b border-slate-200">
                  <tr>
                    {visibleCols.map((col) => (
                      <th key={col} className="py-2 px-3 text-slate-600 whitespace-nowrap">{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {preview.rows.map((row, idx) => (
                    <tr key={idx} className="hover:bg-slate-50">
                      {visibleCols.map((col) => (
                        <td key={col} className="py-2 px-3 text-slate-700 whitespace-nowrap">
                          {row[col] === null || row[col] === undefined ? 'null' : String(row[col])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      ) : (
        <EmptyState
          icon={Database}
          title="No dataset loaded for preview"
          description="Configure MANIFEST_URL in backend/.env to connect your remote Parquet dataset, or upload a local CSV file to inspect its schema, statistics, and preview rows."
        />
      )}
    </div>
  )
}
