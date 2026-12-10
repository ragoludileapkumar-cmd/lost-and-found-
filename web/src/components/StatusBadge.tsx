import React from 'react'
import { useTranslation } from 'react-i18next'

const STYLE_MAP: Record<string, string> = {
  verified: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  approved: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  recovered: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  returned: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  completed: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  ready_for_handover: 'bg-sky-50 text-sky-800 border-sky-200',
  matching: 'bg-lantern-50 text-lantern-900 border-lantern-300',
  proposed: 'bg-lantern-50 text-lantern-900 border-lantern-300',
  pending_admin: 'bg-amber-50 text-amber-800 border-amber-200',
  pending_admin_approval: 'bg-amber-50 text-amber-800 border-amber-200',
  verification_pending: 'bg-amber-50 text-amber-800 border-amber-200',
  handover_pending: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  flagged: 'bg-rose-50 text-rose-800 border-rose-200',
  rejected: 'bg-rose-50 text-rose-800 border-rose-200',
  locked: 'bg-rose-50 text-rose-800 border-rose-200',
  unverified: 'bg-casefile-100 text-casefile-700 border-casefile-300',
  open: 'bg-casefile-100 text-casefile-800 border-casefile-300',
  available: 'bg-sky-50 text-sky-800 border-sky-200',
}

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const { t } = useTranslation()
  const cls = STYLE_MAP[status] || 'bg-casefile-100 text-casefile-800 border-casefile-200'
  const label = t(`status.${status}`, { defaultValue: status.replace(/_/g, ' ') })
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${cls}`}>
      {label}
    </span>
  )
}
