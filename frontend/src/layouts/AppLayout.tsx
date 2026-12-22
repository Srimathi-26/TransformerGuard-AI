import React, { useEffect, useMemo, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  Bell,
  BrainCircuit,
  CalendarCheck2,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  Gauge,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  Settings,
  ShieldAlert,
  User as UserIcon,
  X,
  Zap,
} from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { api } from '../services/api'
import type { AlertItem } from '../types'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/transformers', label: 'Transformer Management', icon: Cpu },
  { to: '/predictions', label: 'AI Failure Prediction', icon: BrainCircuit },
  { to: '/risk-analysis', label: 'Risk Analysis', icon: Activity },
  { to: '/alerts', label: 'Alert Management', icon: ShieldAlert },
  { to: '/maintenance', label: 'Preventive Maintenance', icon: CalendarCheck2 },
  { to: '/datasets', label: 'Dataset Management', icon: Database },
  { to: '/analytics', label: 'Analytics & Reports', icon: BarChart3 },
  { to: '/model-performance', label: 'Model Performance', icon: Gauge },
  { to: '/profile', label: 'User Profile', icon: UserIcon },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [notifOpen, setNotifOpen] = useState(false)
  const [activeAlerts, setActiveAlerts] = useState<AlertItem[]>([])
  const [alertCount, setAlertCount] = useState(0)

  const todayLabel = useMemo(
    () =>
      new Intl.DateTimeFormat('en-IN', {
        weekday: 'short',
        day: '2-digit',
        month: 'short',
        year: 'numeric',
      }).format(new Date()),
    []
  )

  useEffect(() => {
    let mounted = true
    const loadAlerts = async () => {
      try {
        const res = await api.get<{ counts: { new: number; acknowledged: number }; items: AlertItem[] }>(
          '/api/alerts?status=New'
        )
        if (mounted) {
          setActiveAlerts(res.items.slice(0, 5))
          setAlertCount(res.counts.new)
        }
      } catch {
        // silent in header polling
      }
    }
    loadAlerts()
    const timer = setInterval(loadAlerts, 30000)
    const onAlertsChanged = () => loadAlerts()
    window.addEventListener('tg-alerts-changed', onAlertsChanged)
    return () => {
      mounted = false
      clearInterval(timer)
      window.removeEventListener('tg-alerts-changed', onAlertsChanged)
    }
  }, [])

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const q = searchQuery.trim()
    if (!q) return
    if (/^tfr-/i.test(q)) {
      navigate(`/risk-analysis/${q.toUpperCase()}`)
    } else {
      navigate(`/transformers?search=${encodeURIComponent(q)}`)
    }
    setSearchQuery('')
  }

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const sidebarContent = (isMobile = false) => (
    <div className="flex flex-col h-full bg-navy text-slate-200 select-none">
      {/* Brand */}
      <div className="flex items-center justify-between px-4 h-16 border-b border-white/10 shrink-0">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="h-9 w-9 rounded-xl bg-electric flex items-center justify-center shrink-0 shadow-md shadow-blue-900/40">
            <Zap className="h-5 w-5 text-white" />
          </div>
          {(!collapsed || isMobile) && (
            <div className="leading-tight truncate">
              <div className="font-bold text-white text-sm tracking-tight">TransformerGuard</div>
              <div className="text-[10px] font-semibold uppercase tracking-widest text-blue-300">
                AI • Team NEXORA
              </div>
            </div>
          )}
        </div>
        {isMobile ? (
          <button
            onClick={() => setMobileOpen(false)}
            className="p-1.5 rounded-lg hover:bg-white/10 text-slate-300"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="p-1.5 rounded-lg hover:bg-white/10 text-slate-400 hover:text-white transition"
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      {/* Nav links */}
      <nav className="flex-1 overflow-y-auto py-4 px-2.5 space-y-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => isMobile && setMobileOpen(false)}
            title={collapsed && !isMobile ? label : undefined}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-electric text-white shadow-sm shadow-blue-900/40'
                  : 'text-slate-300 hover:bg-white/10 hover:text-white'
              } ${collapsed && !isMobile ? 'justify-center px-2' : ''}`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {(!collapsed || isMobile) && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Bottom hackathon badge */}
      {(!collapsed || isMobile) && (
        <div className="p-3.5 m-2.5 rounded-xl bg-white/5 border border-white/10 text-[11px]">
          <p className="font-semibold text-white">Odisha Energy Hackathon</p>
          <p className="text-slate-400 mt-0.5">2027 • Problem Statement 4</p>
        </div>
      )}
    </div>
  )

  return (
    <div className="min-h-screen flex bg-[#F8FAFC]">
      {/* Desktop sidebar */}
      <aside
        className={`hidden lg:block fixed inset-y-0 left-0 z-30 transition-all duration-200 ${
          collapsed ? 'w-[72px]' : 'w-64'
        }`}
      >
        {sidebarContent(false)}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 max-w-[80vw] h-full shadow-2xl">{sidebarContent(true)}</div>
        </div>
      )}

      {/* Main content area */}
      <div
        className={`flex-1 flex flex-col min-w-0 transition-all duration-200 ${
          collapsed ? 'lg:pl-[72px]' : 'lg:pl-64'
        }`}
      >
        {/* Top bar */}
        <header className="sticky top-0 z-20 h-16 bg-white/95 backdrop-blur border-b border-slate-200/80 px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 flex-1 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden md:flex items-center gap-2 text-navy font-semibold text-sm lg:hidden">
              <Zap className="h-4 w-4 text-electric" />
              TransformerGuard AI
            </div>
            <form onSubmit={handleSearch} className="relative flex-1 max-w-md">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search transformer ID (e.g. TFR-012) or district..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-electric/30 focus:border-electric transition"
              />
            </form>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <span className="hidden sm:inline-block text-xs font-medium text-slate-500 bg-slate-100 px-3 py-1.5 rounded-lg">
              {todayLabel}
            </span>

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={() => setNotifOpen((o) => !o)}
                className="relative p-2 rounded-xl text-slate-600 hover:bg-slate-100 transition"
                title="Active alerts"
              >
                <Bell className="h-5 w-5" />
                {alertCount > 0 && (
                  <span className="absolute top-1 right-1 min-w-[16px] h-4 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center px-1">
                    {alertCount > 99 ? '99+' : alertCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <>
                  <div className="fixed inset-0 z-10" onClick={() => setNotifOpen(false)} />
                  <div className="absolute right-0 mt-2 w-80 bg-white rounded-2xl border border-slate-200 shadow-xl z-20 overflow-hidden">
                    <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
                      <span className="text-xs font-bold uppercase tracking-wide text-navy">
                        New Alerts ({alertCount})
                      </span>
                      <button
                        onClick={() => {
                          setNotifOpen(false)
                          navigate('/alerts')
                        }}
                        className="text-xs font-semibold text-electric hover:underline"
                      >
                        View all
                      </button>
                    </div>
                    <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
                      {activeAlerts.length === 0 ? (
                        <p className="p-4 text-xs text-slate-500 text-center">No unacknowledged alerts.</p>
                      ) : (
                        activeAlerts.map((a) => (
                          <button
                            key={a.id}
                            onClick={() => {
                              setNotifOpen(false)
                              navigate(`/risk-analysis/${a.transformer_id}`)
                            }}
                            className="w-full text-left px-4 py-3 hover:bg-slate-50 transition"
                          >
                            <div className="flex items-center justify-between text-xs">
                              <span className="font-semibold text-navy">{a.transformer_id}</span>
                              <span className="font-semibold text-red-600">{a.severity}</span>
                            </div>
                            <p className="text-xs text-slate-600 mt-0.5 line-clamp-2">{a.category}: {a.description}</p>
                          </button>
                        ))
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>

            {/* Profile */}
            <div className="flex items-center gap-2.5 pl-2 border-l border-slate-200">
              <button
                onClick={() => navigate('/profile')}
                className="flex items-center gap-2.5 rounded-xl px-1.5 py-1 hover:bg-slate-100 transition text-left"
                title="Open User Profile"
              >
                <div className="h-9 w-9 rounded-full bg-[#111827] text-white flex items-center justify-center text-xs font-bold">
                  {(user?.full_name || 'EN')
                    .split(' ')
                    .map((p) => p[0])
                    .slice(0, 2)
                    .join('')
                    .toUpperCase()}
                </div>
                <div className="hidden md:block leading-tight">
                  <div className="text-xs font-semibold text-[#111827]">{user?.full_name}</div>
                  <div className="text-[11px] text-[#64748B]">{user?.role}</div>
                </div>
              </button>
              <button
                onClick={handleLogout}
                title="Sign out"
                className="p-2 rounded-xl text-slate-500 hover:bg-red-50 hover:text-red-600 transition"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
