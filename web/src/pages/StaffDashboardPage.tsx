import React, { useEffect, useState } from 'react'
import { supabase } from '../lib/supabase'
import { apiFetch } from '../lib/api'
import { StatusBadge } from '../components/StatusBadge'

interface OwnershipRow {
  id: string
  status: string
  similarity_score: number
  attempt_count: number
  answers: string[]
  profiles?: { full_name: string; email: string }
  lost_claims?: { title: string }
}

export const StaffDashboardPage: React.FC = () => {
  const [ownerships, setOwnerships] = useState<OwnershipRow[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    const { data } = await supabase
      .from('ownership_claims')
      .select('*, profiles!ownership_claims_claimant_id_fkey(full_name,email), lost_claims(title)')
      .order('created_at', { ascending: false })
    setOwnerships((data as OwnershipRow[]) || [])
  }

  useEffect(() => {
    load()
  }, [])

  const review = async (id: string, decision: 'approved' | 'rejected') => {
    setError(null)
    try {
      await apiFetch(`/api/v1/ownership/${id}/review`, {
        method: 'POST',
        body: JSON.stringify({ decision, reviewer_notes: `Reviewed by staff (${decision})` }),
      })
      await load()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Review failed')
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-serif font-bold text-casefile-900">Staff Casework Desk</h1>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      <section className="casefile-card p-6 space-y-4">
        <h2 className="text-lg font-semibold text-casefile-900">Ownership Verification Queue</h2>
        {ownerships.length === 0 ? (
          <p className="text-sm text-casefile-500">No ownership claims awaiting review.</p>
        ) : (
          <div className="space-y-3">
            {ownerships.map((oc) => (
              <div key={oc.id} className="rounded-lg border border-casefile-200 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-semibold text-casefile-900">
                      {oc.lost_claims?.title || 'Claim'} — {oc.profiles?.full_name}
                    </div>
                    <div className="text-xs text-casefile-600">
                      Similarity: {(oc.similarity_score * 100).toFixed(0)}% · Attempts: {oc.attempt_count}
                    </div>
                  </div>
                  <StatusBadge status={oc.status} />
                </div>
                {oc.answers && oc.answers.length > 0 && (
                  <div className="rounded bg-casefile-50 p-2 text-xs text-casefile-700">
                    Answers: {oc.answers.join(' | ')}
                  </div>
                )}
                {['submitted', 'under_review', 'locked'].includes(oc.status) && (
                  <div className="flex gap-2">
                    <button type="button" onClick={() => review(oc.id, 'approved')} className="btn-primary text-xs py-1.5">
                      Approve Ownership
                    </button>
                    <button type="button" onClick={() => review(oc.id, 'rejected')} className="btn-secondary text-xs py-1.5">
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
