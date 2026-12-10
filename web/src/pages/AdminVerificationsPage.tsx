import React, { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'
import { StatusBadge } from '../components/StatusBadge'
import { DemoBadge } from '../components/DemoBadge'

interface IdQueueItem {
  id: string
  status: string
  match_score: number
  is_demo: boolean
  ocr_extracted: Record<string, unknown>
  profiles?: { full_name: string; email: string; institutional_id_number: string }
}

interface HandoverQueueItem {
  id: string
  status: string
  requires_admin_approval: boolean
  lost_claims?: { title: string }
  found_reports_public?: { title: string; inventory_code: string }
}

export const AdminVerificationsPage: React.FC = () => {
  const [idItems, setIdItems] = useState<IdQueueItem[]>([])
  const [handovers, setHandovers] = useState<HandoverQueueItem[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    try {
      const [idRes, hRes] = await Promise.all([
        apiFetch<{ items: IdQueueItem[] }>('/api/v1/identity/pending'),
        apiFetch<{ items: HandoverQueueItem[] }>('/api/v1/handovers'),
      ])
      setIdItems(idRes.items)
      setHandovers(hRes.items.filter((h) => h.status === 'pending_admin_approval'))
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load admin queues')
    }
  }

  useEffect(() => {
    load()
  }, [])

  const reviewId = async (id: string, decision: 'verified' | 'rejected') => {
    setError(null)
    try {
      await apiFetch(`/api/v1/identity/${id}/review`, {
        method: 'POST',
        body: JSON.stringify({ decision, review_notes: `Admin ${decision}` }),
      })
      await load()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Action failed')
    }
  }

  const approveHandover = async (id: string) => {
    setError(null)
    try {
      await apiFetch(`/api/v1/handovers/${id}/approve`, { method: 'POST' })
      await load()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Handover approval failed')
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-serif font-bold text-casefile-900">
        Admin Verifications &amp; Valuable Handover Approvals
      </h1>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      <section className="casefile-card p-6 space-y-4">
        <h2 className="text-lg font-semibold text-casefile-900">
          Valuable-Item Handover Approvals ({handovers.length})
        </h2>
        {handovers.length === 0 ? (
          <p className="text-sm text-casefile-500">No valuable handovers awaiting admin approval.</p>
        ) : (
          <div className="space-y-3">
            {handovers.map((h) => (
              <div key={h.id} className="rounded-lg border border-casefile-200 p-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="font-semibold text-casefile-900">
                    {h.found_reports_public?.title || h.lost_claims?.title}
                  </div>
                  <div className="text-xs font-mono text-casefile-600">
                    {h.found_reports_public?.inventory_code}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={h.status} />
                  <button type="button" onClick={() => approveHandover(h.id)} className="btn-lantern text-xs py-1.5">
                    Approve Valuable Handover
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="casefile-card p-6 space-y-4">
        <h2 className="text-lg font-semibold text-casefile-900">ID Verification Queue ({idItems.length})</h2>
        {idItems.length === 0 ? (
          <p className="text-sm text-casefile-500">No ID verifications in queue.</p>
        ) : (
          <div className="space-y-3">
            {idItems.map((item) => (
              <div key={item.id} className="rounded-lg border border-casefile-200 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-semibold text-casefile-900">
                      {item.profiles?.full_name} ({item.profiles?.institutional_id_number})
                    </div>
                    <div className="text-xs text-casefile-600">{item.profiles?.email}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={item.status} />
                    <DemoBadge isDemo={item.is_demo} />
                    <span className="text-xs font-mono">
                      Score: {(Number(item.match_score) * 100).toFixed(0)}%
                    </span>
                  </div>
                </div>
                {item.status === 'pending_admin' && (
                  <div className="flex gap-2">
                    <button type="button" onClick={() => reviewId(item.id, 'verified')} className="btn-primary text-xs py-1.5">
                      Verify Member
                    </button>
                    <button type="button" onClick={() => reviewId(item.id, 'rejected')} className="btn-secondary text-xs py-1.5">
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
