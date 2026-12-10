import React, { useCallback, useEffect, useState } from 'react'
import { Upload, ShieldCheck } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { supabase } from '../lib/supabase'
import { apiFetch } from '../lib/api'
import { StatusBadge } from '../components/StatusBadge'
import { DemoBadge } from '../components/DemoBadge'

interface VerificationRecord {
  id: string
  storage_path: string
  ocr_extracted: Record<string, unknown>
  match_score: number
  is_demo: boolean
  status: string
  review_notes: string | null
  created_at: string
}

export const VerifyIdPage: React.FC = () => {
  const { user, profile, refreshProfile } = useAuth()
  const [file, setFile] = useState<File | null>(null)
  const [records, setRecords] = useState<VerificationRecord[]>([])
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadHistory = useCallback(async () => {
    if (!user?.id) return
    const { data } = await supabase
      .from('id_verifications')
      .select('*')
      .eq('user_id', user.id)
      .order('created_at', { ascending: false })
    setRecords((data as VerificationRecord[]) || [])
  }, [user?.id])

  useEffect(() => {
    loadHistory()
  }, [loadHistory])

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!user || !file) return
    setError(null)
    setSubmitting(true)
    try {
      const path = `${user.id}/${Date.now()}-${file.name}`
      const { error: upErr } = await supabase.storage.from('id-cards').upload(path, file)
      if (upErr) throw upErr

      await apiFetch('/api/v1/identity/verify', {
        method: 'POST',
        body: JSON.stringify({ storage_path: path, filename_hint: file.name }),
      })
      await refreshProfile()
      await loadHistory()
      setFile(null)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to submit ID verification')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="casefile-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-lantern-700" aria-hidden="true" />
            <h1 className="text-xl font-bold text-casefile-900">Institutional ID Verification</h1>
          </div>
          {profile && <StatusBadge status={profile.verification_status} />}
        </div>

        <p className="text-sm text-casefile-600">
          Upload a photo of your institutional ID card. Our Identity Agent runs OCR and matches it
          against your institution&apos;s membership roster before an admin approves your account.
        </p>

        {error && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            {error}
          </div>
        )}

        <form onSubmit={handleUpload} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">
              ID Card Image (PNG / JPG)
            </label>
            <input
              type="file"
              accept="image/*"
              required
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="input-field"
            />
          </div>
          <button
            type="submit"
            disabled={submitting || !file || profile?.verification_status === 'verified'}
            className="btn-primary"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            {submitting ? 'Running Identity OCR...' : 'Upload & Verify ID'}
          </button>
        </form>
      </div>

      <div className="casefile-card p-6 space-y-3">
        <h2 className="text-base font-semibold text-casefile-900">Submission History</h2>
        {records.length === 0 ? (
          <p className="text-sm text-casefile-500">No ID verification submissions yet.</p>
        ) : (
          <div className="space-y-3">
            {records.map((r) => (
              <div key={r.id} className="rounded-lg border border-casefile-200 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge status={r.status} />
                    <DemoBadge isDemo={r.is_demo} />
                  </div>
                  <span className="text-xs font-mono text-casefile-600">
                    Roster match score: {(Number(r.match_score) * 100).toFixed(0)}%
                  </span>
                </div>
                <pre className="rounded bg-casefile-50 p-2 text-xs font-mono overflow-x-auto">
                  {JSON.stringify(r.ocr_extracted, null, 2)}
                </pre>
                {r.review_notes && (
                  <p className="text-xs text-casefile-700">Admin note: {r.review_notes}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
