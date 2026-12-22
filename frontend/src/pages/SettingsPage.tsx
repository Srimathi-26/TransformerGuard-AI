import { useEffect, useState } from 'react'
import { Shield, Server, User as UserIcon } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { api } from '../services/api'
import { Card, PageHeader, StatusBadge } from '../components/ui'

interface HealthInfo {
  status: string
  app: string
  version: string
  team: string
  remote_dataset_configured: boolean
}

export function SettingsPage() {
  const { user } = useAuth()
  const [health, setHealth] = useState<HealthInfo | null>(null)

  useEffect(() => {
    api.get<HealthInfo>('/api/health').then(setHealth).catch(() => {})
  }, [])

  return (
    <div className="space-y-5 max-w-4xl">
      <PageHeader
        title="System Settings"
        subtitle="Engineer profile, risk classification policy, and backend integration status."
      />

      <Card className="p-5">
        <div className="flex items-center gap-2.5 mb-4">
          <UserIcon className="h-5 w-5 text-electric" />
          <h2 className="text-sm font-bold text-navy">Authenticated Engineer Profile</h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Full Name</div>
            <div className="font-semibold text-navy mt-0.5">{user?.full_name}</div>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Email Address</div>
            <div className="font-semibold text-navy mt-0.5">{user?.email}</div>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Role</div>
            <div className="font-semibold text-navy mt-0.5">{user?.role}</div>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Department</div>
            <div className="font-semibold text-navy mt-0.5">{user?.department}</div>
          </div>
        </div>
      </Card>

      <Card className="p-5">
        <div className="flex items-center gap-2.5 mb-4">
          <Shield className="h-5 w-5 text-electric" />
          <h2 className="text-sm font-bold text-navy">Risk Classification Thresholds</h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-xl border border-red-200 bg-red-50 p-4">
            <div className="font-bold text-red-700 text-sm">High Risk: 70 – 100</div>
            <p className="text-red-800/80 mt-1">Immediate inspection recommended within 48 hours; generates high-priority alert.</p>
          </div>
          <div className="rounded-xl border border-violet-200 bg-violet-50 p-4">
            <div className="font-bold text-[#7C3AED] text-sm">Medium Risk: 40 – 69</div>
            <p className="text-violet-900/80 mt-1">Priority preventive maintenance review within 2 weeks and peak-load tracking.</p>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
            <div className="font-bold text-emerald-700 text-sm">Low Risk: 0 – 39</div>
            <p className="text-emerald-800/80 mt-1">Healthy baseline; continue routine scheduled inspection cycles.</p>
          </div>
        </div>
      </Card>

      <Card className="p-5">
        <div className="flex items-center gap-2.5 mb-4">
          <Server className="h-5 w-5 text-electric" />
          <h2 className="text-sm font-bold text-navy">Backend & Security Configuration</h2>
        </div>
        <div className="space-y-2.5 text-xs">
          <div className="flex items-center justify-between py-2 border-b border-slate-100">
            <span className="text-slate-600">API Server Status</span>
            <StatusBadge status={health?.status === 'ok' ? 'Connected' : 'Delayed'} />
          </div>
          <div className="flex items-center justify-between py-2 border-b border-slate-100">
            <span className="text-slate-600">Platform Version</span>
            <span className="font-mono font-semibold text-navy">{health?.app || 'TransformerGuard AI'} v{health?.version || '1.0.0'}</span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-slate-100">
            <span className="text-slate-600">Remote Parquet Manifest (backend/.env)</span>
            <StatusBadge status={health?.remote_dataset_configured ? 'Connected' : 'Not Configured'} />
          </div>
          <div className="flex items-center justify-between py-2">
            <span className="text-slate-600">Storage Credential Exposure</span>
            <span className="text-emerald-700 font-semibold">Protected (Backend-Only)</span>
          </div>
        </div>
      </Card>
    </div>
  )
}
