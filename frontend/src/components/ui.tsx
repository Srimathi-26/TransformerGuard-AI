import React from 'react'
import { Info, Loader2 } from 'lucide-react'

export function Card({
  children,
  className = '',
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div
      className={`bg-white rounded-2xl border border-slate-200/80 shadow-card ${className}`}
    >
      {children}
    </div>
  )
}

export function RiskBadge({
  category,
  score,
}: {
  category: string
  score?: number
}) {
  const norm = category.toLowerCase()
  const style =
    norm === 'high' || norm === 'critical'
      ? 'bg-red-50 text-red-700 border-red-200'
      : norm === 'medium'
      ? 'bg-violet-50 text-violet-700 border-violet-200'
      : 'bg-emerald-50 text-emerald-700 border-emerald-200'
  const dot =
    norm === 'high' || norm === 'critical'
      ? 'bg-red-600'
      : norm === 'medium'
      ? 'bg-violet-600'
      : 'bg-emerald-600'

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {category}
      {score !== undefined ? ` (${score.toFixed(1)})` : ''}
    </span>
  )
}

export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    New: 'bg-red-50 text-red-700 border-red-200',
    Acknowledged: 'bg-violet-50 text-violet-700 border-violet-200',
    Resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Scheduled: 'bg-blue-50 text-blue-700 border-blue-200',
    'In Progress': 'bg-violet-50 text-violet-700 border-violet-200',
    Completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Delayed: 'bg-red-50 text-red-700 border-red-200',
    Connected: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Ready: 'bg-blue-50 text-blue-700 border-blue-200',
    'Not Configured': 'bg-slate-100 text-slate-700 border-slate-200',
    'Connection Failed': 'bg-red-50 text-red-700 border-red-200',
    'Invalid Manifest': 'bg-red-50 text-red-700 border-red-200',
    'Connection Timeout': 'bg-red-50 text-red-700 border-red-200',
    'Empty Manifest': 'bg-slate-100 text-slate-700 border-slate-200',
    Trained: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  }
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        map[status] || 'bg-slate-100 text-slate-700 border-slate-200'
      }`}
    >
      {status}
    </span>
  )
}

export function SourceBadge({ source, isSynthetic }: { source: string; isSynthetic?: boolean }) {
  if (source === 'REAL_DATASET_MODEL' && !isSynthetic) {
    return (
      <span className="inline-flex items-center rounded-md bg-blue-50 border border-blue-200 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-blue-700">
        Trained ML Model
      </span>
    )
  }
  if (source === 'SYNTHETIC_DEMO_MODEL') {
    return (
      <span className="inline-flex items-center rounded-md bg-violet-50 border border-violet-200 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-violet-700">
        Demo ML Model
      </span>
    )
  }
  return (
    <span className="inline-flex items-center rounded-md bg-slate-100 border border-slate-200 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-700">
      Simulated Demo
    </span>
  )
}

export function DemoBanner({ text }: { text?: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-xl border border-slate-200 bg-slate-100/90 px-4 py-2.5 text-xs sm:text-sm text-slate-700">
      <Info className="h-4 w-4 text-electric shrink-0" />
      <span className="font-medium">
        {text || 'SIMULATED DEMONSTRATION DATA – NOT ACTUAL DISCOM RECORDS'}
      </span>
    </div>
  )
}

export function LoadingState({ label = 'Loading data...' }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-slate-500">
      <Loader2 className="h-8 w-8 animate-spin text-electric mb-3" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  )
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: React.ComponentType<{ className?: string }>
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-14 px-6 bg-slate-50/70 rounded-2xl border border-dashed border-slate-300">
      <div className="h-12 w-12 rounded-2xl bg-slate-100 flex items-center justify-center mb-3 text-slate-500">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      <p className="text-xs text-slate-500 mt-1 max-w-md">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string
  subtitle?: string
  actions?: React.ReactNode
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#111827]">{title}</h1>
        {subtitle && <p className="text-sm text-[#64748B] mt-0.5">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}
