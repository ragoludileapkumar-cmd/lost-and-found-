import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, Cpu, ArrowRight } from 'lucide-react'
import { apiFetch } from '../lib/api'
import type { AgentRun, LostClaim, MatchRecord } from '../lib/types'
import { StatusBadge } from '../components/StatusBadge'
import { DemoBadge } from '../components/DemoBadge'

export const ClaimDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const [claim, setClaim] = useState<LostClaim | null>(null)
  const [matches, setMatches] = useState<MatchRecord[]>([])
  const [agentRuns, setAgentRuns] = useState<AgentRun[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    setLoading(true)
    apiFetch<{ claim: LostClaim; matches: MatchRecord[]; agent_runs: AgentRun[] }>(
      `/api/v1/claims/${id}`
    )
      .then((res) => {
        setClaim(res.claim)
        setMatches(res.matches)
        setAgentRuns(res.agent_runs)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load claim'))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <div className="text-sm text-casefile-600">Loading casefile...</div>
  if (error || !claim) {
    return (
      <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
        {error || 'Claim not found'}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="casefile-card p-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-2xl font-serif font-bold text-casefile-900">{claim.title}</h1>
          <div className="flex items-center gap-2">
            <StatusBadge status={claim.status} />
            <DemoBadge isDemo={claim.is_demo} />
          </div>
        </div>
        <p className="text-sm text-casefile-700">{claim.description}</p>

        {claim.duplicate_of_id && (
          <div className="flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Possible duplicate of an earlier claim ({claim.duplicate_of_id}).
            </span>
          </div>
        )}

        {claim.suspicious_score >= 0.7 && (
          <div className="flex items-center gap-2 rounded-lg border border-rose-300 bg-rose-50 p-3 text-xs text-rose-900">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Flagged for staff review (score {claim.suspicious_score.toFixed(2)}):{' '}
              {(claim.suspicious_reasons || []).join('; ')}
            </span>
          </div>
        )}
      </div>

      <section className="casefile-card p-6 space-y-4">
        <h2 className="text-lg font-semibold text-casefile-900">
          Ranked Candidate Matches ({matches.length})
        </h2>
        {matches.length === 0 ? (
          <p className="text-sm text-casefile-500">No candidate matches found yet.</p>
        ) : (
          <div className="space-y-3">
            {matches.map((m) => (
              <div key={m.id} className="rounded-lg border border-casefile-200 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-semibold text-casefile-900">
                      {m.found_reports_public?.title || 'Found Item'}
                    </div>
                    <div className="text-xs text-casefile-600">
                      {m.found_reports_public?.public_description}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-md bg-casefile-900 px-2.5 py-1 text-xs font-mono font-bold text-lantern-300">
                      {(m.total_score * 100).toFixed(0)}% Match
                    </span>
                    <StatusBadge status={m.status} />
                    <DemoBadge isDemo={m.is_demo} />
                  </div>
                </div>
                <p className="text-xs text-casefile-700">{m.explanation}</p>
                <Link to={`/matches/${m.id}`} className="btn-lantern text-xs py-1.5 px-3">
                  Inspect &amp; Verify Ownership
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="casefile-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Cpu className="h-5 w-5 text-lantern-700" aria-hidden="true" />
          <h2 className="text-lg font-semibold text-casefile-900">AI Investigation Log</h2>
        </div>
        {agentRuns.length === 0 ? (
          <p className="text-sm text-casefile-500">No agent run logs recorded for this claim yet.</p>
        ) : (
          <div className="space-y-2">
            {agentRuns.map((run) => (
              <div key={run.id} className="rounded-lg border border-casefile-200 bg-casefile-50 p-3 text-xs space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-casefile-900">
                    agent:{run.agent_name} · {run.model_or_mode}
                  </span>
                  <div className="flex items-center gap-2">
                    <DemoBadge isDemo={run.is_demo} />
                    <span className="font-mono text-casefile-600">{run.duration_ms}ms</span>
                  </div>
                </div>
                <pre className="overflow-x-auto text-[11px] text-casefile-700">
                  {JSON.stringify(run.output_summary, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
