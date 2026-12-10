import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { PackageCheck, QrCode } from 'lucide-react'
import { apiFetch } from '../lib/api'
import { StatusBadge } from '../components/StatusBadge'

interface HandoverRow {
  id: string
  status: string
  requires_admin_approval: boolean
  admin_approved_by: string | null
  lost_claims?: { title: string; is_valuable: boolean }
  found_reports_public?: { title: string; inventory_code: string }
  qr_receipts?: Array<{ id: string; receipt_code: string }> | { id: string; receipt_code: string } | null
}

export const InventoryPage: React.FC = () => {
  const [handovers, setHandovers] = useState<HandoverRow[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    try {
      const res = await apiFetch<{ items: HandoverRow[] }>('/api/v1/handovers')
      setHandovers(res.items)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load handovers')
    }
  }

  useEffect(() => {
    load()
  }, [])

  const complete = async (id: string) => {
    setError(null)
    try {
      await apiFetch(`/api/v1/handovers/${id}/complete`, {
        method: 'POST',
        body: JSON.stringify({ notes: 'Completed at security desk' }),
      })
      await load()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Cannot complete handover')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <PackageCheck className="h-6 w-6 text-lantern-700" aria-hidden="true" />
        <h1 className="text-2xl font-serif font-bold text-casefile-900">
          Security Inventory &amp; Handovers
        </h1>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      <div className="casefile-card p-6 space-y-3">
        {handovers.length === 0 ? (
          <p className="text-sm text-casefile-500">No active handovers.</p>
        ) : (
          handovers.map((h) => {
            const receipt = Array.isArray(h.qr_receipts) ? h.qr_receipts[0] : h.qr_receipts
            return (
              <div key={h.id} className="rounded-lg border border-casefile-200 p-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="font-semibold text-casefile-900">
                    {h.found_reports_public?.title || h.lost_claims?.title}
                  </div>
                  <div className="text-xs text-casefile-600 font-mono">
                    {h.found_reports_public?.inventory_code || 'INV'} ·{' '}
                    {h.requires_admin_approval ? 'Valuable (Admin gate)' : 'Standard'}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={h.status} />
                  {h.status === 'ready_for_handover' && (
                    <button type="button" onClick={() => complete(h.id)} className="btn-primary text-xs py-1.5">
                      Complete Handover &amp; Issue QR
                    </button>
                  )}
                  {receipt && (
                    <Link to={`/receipts/${receipt.id}`} className="btn-lantern text-xs py-1.5">
                      <QrCode className="h-3.5 w-3.5" aria-hidden="true" />
                      {receipt.receipt_code}
                    </Link>
                  )}
                </div>
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
