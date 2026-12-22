import React, { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Eye, EyeOff, Lock } from 'lucide-react'
import { api } from '../services/api'
import { useToast } from '../hooks/useToast'
import { AuthShell } from '../components/AuthIllustration'

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { notify } = useToast()

  const token = searchParams.get('token') || ''
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!token) {
      setError('Missing password reset token. Please request a new reset link.')
      return
    }
    if (newPassword !== confirmPassword) {
      setError('New password and confirmation password do not match.')
      return
    }
    setSubmitting(true)
    try {
      const res = await api.post<{ message: string }>('/api/auth/reset-password', {
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
      })
      notify(res.message, 'success')
      navigate('/login')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reset password.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthShell>
      <div className="bg-white rounded-3xl border border-slate-200/90 shadow-card p-7 sm:p-9">
        <h2 className="text-2xl font-bold text-[#111827] tracking-tight">Choose a new password</h2>
        <p className="text-sm text-[#64748B] mt-1">
          Create a strong password (minimum 8 characters, uppercase, lowercase, and a number).
        </p>

        {error && (
          <div className="mt-5 rounded-xl bg-red-50 border border-red-200 px-3.5 py-2.5 text-xs font-medium text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#1E293B] mb-1.5">New password</label>
            <div className="relative">
              <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type={showPassword ? 'text' : 'password'}
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-xl border border-slate-300 pl-10 pr-10 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/25 focus:border-[#2563EB]"
              />
              <button
                type="button"
                onClick={() => setShowPassword((s) => !s)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#1E293B] mb-1.5">Confirm new password</label>
            <div className="relative">
              <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type={showPassword ? 'text' : 'password'}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full rounded-xl border border-slate-300 pl-10 pr-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/25 focus:border-[#2563EB]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold py-2.5 text-sm shadow-sm transition disabled:opacity-60"
          >
            {submitting ? 'Updating Password...' : 'Update Password'}
          </button>
        </form>

        <div className="mt-5 text-center text-xs">
          <Link to="/login" className="font-semibold text-[#2563EB] hover:underline">
            Return to Sign In
          </Link>
        </div>
      </div>
    </AuthShell>
  )
}
