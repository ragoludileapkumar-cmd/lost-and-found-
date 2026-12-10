import React from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './contexts/AuthContext'
import { Layout } from './components/Layout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { LandingPage } from './pages/LandingPage'
import { AuthPage } from './pages/AuthPage'
import { VerifyIdPage } from './pages/VerifyIdPage'
import { DashboardPage } from './pages/DashboardPage'
import { NewClaimPage } from './pages/NewClaimPage'
import { NewFoundPage } from './pages/NewFoundPage'
import { ClaimDetailPage } from './pages/ClaimDetailPage'
import { MatchDetailPage } from './pages/MatchDetailPage'
import { MessagesPage } from './pages/MessagesPage'
import { NotificationsPage } from './pages/NotificationsPage'
import { StaffDashboardPage } from './pages/StaffDashboardPage'
import { InventoryPage } from './pages/InventoryPage'
import { AdminVerificationsPage } from './pages/AdminVerificationsPage'
import { AdminSettingsPage } from './pages/AdminSettingsPage'
import { AnalyticsPage } from './pages/AnalyticsPage'
import { ReceiptPage } from './pages/ReceiptPage'
import { VerifyReceiptPage } from './pages/VerifyReceiptPage'

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/auth" element={<AuthPage />} />
            <Route path="/verify-receipt/:token" element={<VerifyReceiptPage />} />

            <Route
              path="/verify-id"
              element={
                <ProtectedRoute>
                  <VerifyIdPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <DashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/claims/new"
              element={
                <ProtectedRoute>
                  <NewClaimPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/found/new"
              element={
                <ProtectedRoute>
                  <NewFoundPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/claims/:id"
              element={
                <ProtectedRoute>
                  <ClaimDetailPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/matches/:id"
              element={
                <ProtectedRoute>
                  <MatchDetailPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/messages"
              element={
                <ProtectedRoute>
                  <MessagesPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/notifications"
              element={
                <ProtectedRoute>
                  <NotificationsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/analytics"
              element={
                <ProtectedRoute>
                  <AnalyticsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/receipts/:id"
              element={
                <ProtectedRoute>
                  <ReceiptPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/staff"
              element={
                <ProtectedRoute roles={['staff', 'security', 'admin']}>
                  <StaffDashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/inventory"
              element={
                <ProtectedRoute roles={['staff', 'security', 'admin']}>
                  <InventoryPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/verifications"
              element={
                <ProtectedRoute roles={['admin']}>
                  <AdminVerificationsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/settings"
              element={
                <ProtectedRoute roles={['admin']}>
                  <AdminSettingsPage />
                </ProtectedRoute>
              }
            />
          </Routes>
        </Layout>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
