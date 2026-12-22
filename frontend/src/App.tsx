import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './hooks/useAuth'
import { ToastProvider } from './hooks/useToast'
import { AppLayout } from './layouts/AppLayout'
import { LoadingState } from './components/ui'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { ForgotPasswordPage } from './pages/ForgotPasswordPage'
import { ResetPasswordPage } from './pages/ResetPasswordPage'
import { DashboardPage } from './pages/DashboardPage'
import { TransformersPage } from './pages/TransformersPage'
import { PredictionsPage } from './pages/PredictionsPage'
import { RiskAnalysisPage } from './pages/RiskAnalysisPage'
import { AlertsPage } from './pages/AlertsPage'
import { MaintenancePage } from './pages/MaintenancePage'
import { DatasetsPage } from './pages/DatasetsPage'
import { AnalyticsPage } from './pages/AnalyticsPage'
import { ModelPerformancePage } from './pages/ModelPerformancePage'
import { ProfilePage } from './pages/ProfilePage'
import { SettingsPage } from './pages/SettingsPage'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC]">
        <LoadingState label="Verifying secure session..." />
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="transformers" element={<TransformersPage />} />
              <Route path="predictions" element={<PredictionsPage />} />
              <Route path="risk-analysis" element={<RiskAnalysisPage />} />
              <Route path="risk-analysis/:id" element={<RiskAnalysisPage />} />
              <Route path="alerts" element={<AlertsPage />} />
              <Route path="maintenance" element={<MaintenancePage />} />
              <Route path="datasets" element={<DatasetsPage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
              <Route path="model-performance" element={<ModelPerformancePage />} />
              <Route path="profile" element={<ProfilePage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  )
}
