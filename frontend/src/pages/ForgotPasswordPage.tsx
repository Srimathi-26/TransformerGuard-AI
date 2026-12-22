import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, Mail, AlertCircle } from 'lucide-react'
import { api } from '../services/api'
import { AuthShell } from '../components/AuthIllustration'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [statusMsg, setStatusMsg] = useState('')
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setStatusMsg('')
    setSubmitting(true)
    try {
      const res = await api.post<{ message: string }>('/api/auth/forgot-password', {
        email: email.trim(),
      })
      setStatusMsg(res.message)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to process password reset request.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthShell>
      <div className="bg-white rounded-3xl border border-slate-200/90 shadow-card p-7 sm:p-9">
        <Link
          to="/login"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#64748B] hover:text-[#111827] mb-5"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Sign In
        </Link>

        <h2 className="text-2xl font-bold text-[#111827] tracking-tight">Reset your password</h2>
        <p className="text-sm text-[#64748B] mt-1">
          Enter your registered email address. If SMTP email delivery is configured on the server, we will send a time-limited reset link.
        </p>

        {error && (
          <div className="mt-5 flex items-start gap-2.5 rounded-xl bg-red-50 border border-red-200 px-3.5 py-3 text-xs font-medium text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {statusMsg && (
          <div className="mt-5 flex items-start gap-2.5 rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-3 text-xs font-medium text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{statusMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#1E293B] mb-1.5">
              Registered email address
            </label>
            <div className="relative">
              <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@utility.com"
                className="w-full rounded-xl border border-slate-300 pl-10 pr-3.5 py-2.5 text-sm text-[#1E293B] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/25 focus:border-[#2563EB]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold py-2.5 text-sm shadow-sm transition disabled:opacity-60"
          >
            {submitting ? 'Sending Reset Link...' : 'Send Reset Link'}
          </button>
        </form>
      </div>
    </AuthShell>
  )
}
