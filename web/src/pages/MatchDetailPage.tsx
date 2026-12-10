import React, { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ShieldAlert, CheckCircle2 } from 'lucide-react'
import { apiFetch } from '../lib/api'
import type { MatchRecord } from '../lib/types'
import { StatusBadge } from '../components/StatusBadge'
import { DemoBadge } from '../components/DemoBadge'

interface OwnershipClaimData {
  id: string
  status: string
  attempt_count: number
  similarity_score: number
  questions: Array<{ id: string; prompt: string }>
}

export const MatchDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const [match, setMatch] = useState<MatchRecord | null>(null)
  const [ownership, setOwnership] = useState<OwnershipClaimData | null>(null)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    if (!id) return
    setLoading(true)
    try {
      const res = await apiFetch<{ match: MatchRecord; ownership_claim: OwnershipClaimData | null }>(
        `/api/v1/matches/${id}`
      )
      setMatch(res.match)
      setOwnership(res.ownership_claim)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load match')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    load()
  }, [load])

  const startVerification = async () => {
    if (!id) return
    setError(null)
    setSubmitting(true)
    try {
      const res = await apiFetch<{ ownership_claim: OwnershipClaimData }>('/api/v1/ownership/start', {
        method: 'POST',
        body: JSON.stringify({ match_id: id }),
      })
      setOwnership(res.ownership_claim)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not start verification')
    } finally {
      setSubmitting(false)
    }
  }

  const submitAnswers = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!ownership) return
    setError(null)
    setFeedback(null)
    setSubmitting(true)
    try {
      const answerList = ownership.questions.map((q) => answers[q.id] || '')
      const res = await apiFetch<{
        status: string
        similarity_score: number
        attempt_count: number
        max_attempts: number
        locked: boolean
      }>(`/api/v1/ownership/${ownership.id}/answer`, {
        method: 'POST',
        body: JSON.stringify({ answers: answerList }),
      })
      setFeedback(
        `Submitted (similarity ${(res.similarity_score * 100).toFixed(0)}%, attempt ${res.attempt_count}/${res.max_attempts}) — Status: ${res.status}`
      )
      await load()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to submit answers')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <div className="text-sm text-casefile-600">Loading match...</div>
  if (!match) return <div className="text-sm text-rose-700">{error || 'Match not found'}</div>

  const bd = match.score_breakdown

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="casefile-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-serif font-bold text-casefile-900">
            Match Investigation · {(match.total_score * 100).toFixed(0)}%
          </h1>
          <div className="flex items-center gap-2">
            <StatusBadge status={match.status} />
            <DemoBadge isDemo={match.is_demo} />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 text-sm">
          <div className="rounded-lg border border-casefile-200 p-3">
            <div className="text-xs font-semibold uppercase text-casefile-500">Lost Claim</div>
            <div className="font-semibold text-casefile-900">{match.lost_claims?.title}</div>
            <p className="text-xs text-casefile-600 mt-1">{match.lost_claims?.description}</p>
          </div>
          <div className="rounded-lg border border-casefile-200 p-3">
            <div className="text-xs font-semibold uppercase text-casefile-500">Found Report (Public)</div>
            <div className="font-semibold text-casefile-900">{match.found_reports_public?.title}</div>
            <p className="text-xs text-casefile-600 mt-1">{match.found_reports_public?.public_description}</p>
          </div>
        </div>

        <div className="grid grid-cols-5 gap-2 text-center text-xs">
          {(['vec', 'attr', 'cat', 'loc', 'time'] as const).map((k) => (
            <div key={k} className="rounded-lg bg-casefile-100 p-2">
              <div className="uppercase text-[10px] text-casefile-500">{k}</div>
              <div className="font-mono font-bold text-casefile-900">{((bd?.[k] || 0) * 100).toFixed(0)}%</div>
            </div>
          ))}
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{match.explanation}</span>
        </div>
      </div>

      <div className="casefile-card p-6 space-y-4">
        <h2 className="text-lg font-semibold text-casefile-900">Ownership Verification</h2>

        {error && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            {error}
          </div>
        )}
        {feedback && (
          <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            <span>{feedback}</span>
          </div>
        )}

        {!ownership ? (
          <button type="button" onClick={startVerification} disabled={submitting} className="btn-lantern">
            {submitting ? 'Generating Questions...' : 'Start Ownership Verification'}
          </button>
        ) : (
          <form onSubmit={submitAnswers} className="space-y-4">
            <div className="flex items-center justify-between text-xs text-casefile-600">
              <StatusBadge status={ownership.status} />
              <span>Attempts: {ownership.attempt_count}</span>
            </div>

            {ownership.questions.map((q) => (
              <div key={q.id} className="space-y-1">
                <label className="block text-xs font-medium text-casefile-800">{q.prompt}</label>
                <input
                  type="text"
                  required
                  disabled={ownership.status === 'locked' || ownership.status === 'approved'}
                  value={answers[q.id] || ''}
                  onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                  className="input-field"
                />
              </div>
            ))}

            <button
              type="submit"
              disabled={submitting || ownership.status === 'locked' || ownership.status === 'approved'}
              className="btn-primary"
            >
              {ownership.status === 'locked'
                ? 'Locked — Staff Review Required'
                : ownership.status === 'approved'
                ? 'Ownership Approved'
                : submitting
                ? 'Evaluating...'
                : 'Submit Verification Answers'}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
