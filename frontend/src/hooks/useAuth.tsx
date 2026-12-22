import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getStoredToken, setStoredToken } from '../services/api'
import type { User } from '../types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string, rememberMe?: boolean) => Promise<void>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
  setUser: React.Dispatch<React.SetStateAction<User | null>>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const verifySession = useCallback(async () => {
    try {
      const me = await api.get<User>('/api/auth/me')
      setUser(me)
    } catch {
      if (getStoredToken()) setStoredToken(null)
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    verifySession()
    const onExpired = () => setUser(null)
    window.addEventListener('tg-auth-expired', onExpired)
    return () => window.removeEventListener('tg-auth-expired', onExpired)
  }, [verifySession])

  const login = async (email: string, password: string, rememberMe = false) => {
    const data = await api.post<{ access_token: string; user: User }>('/api/auth/login', {
      email,
      password,
      remember_me: rememberMe,
    })
    setStoredToken(data.access_token, rememberMe)
    setUser(data.user)
  }

  const logout = async () => {
    try {
      await api.post('/api/auth/logout')
    } catch {
      // ignore network error on logout
    }
    setStoredToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider
      value={{ user, loading, login, logout, refreshUser: verifySession, setUser }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
