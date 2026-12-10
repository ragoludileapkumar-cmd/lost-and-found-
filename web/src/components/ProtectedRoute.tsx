import React from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import type { MemberRole } from '../lib/types'

interface ProtectedRouteProps {
  children: React.ReactNode
  roles?: MemberRole[]
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ children, roles }) => {
  const { user, profile, loading } = useAuth()

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center text-sm text-casefile-600">
        Loading casefile...
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/auth" replace />
  }

  if (roles && profile && !profile.is_super_admin && !roles.includes(profile.role)) {
    return <Navigate to="/dashboard" replace />
  }

  return <>{children}</>
}
