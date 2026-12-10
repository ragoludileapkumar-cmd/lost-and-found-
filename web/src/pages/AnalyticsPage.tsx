import React, { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'
import type { CampusZone } from '../lib/types'
import { CampusHeatmap } from '../components/CampusHeatmap'

interface AnalyticsSummary {
  total_claims: number
  total_found: number
  recovered_count: number
  flagged_count: number
  recovery_rate_pct: number
  claims_by_category: Record<string, number>
  zone_heatmap: CampusZone[]
}

export const AnalyticsPage: React.FC = () => {
  const [data, setData] = useState<AnalyticsSummary | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    apiFetch<AnalyticsSummary>('/api/v1/analytics/summary')
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load analytics'))
  }, [])

  if (error) {
    return (
      <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
        {error}
      </div>
    )
  }
  if (!data) return <div className="text-sm text-casefile-600">Loading analytics...</div>

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-serif font-bold text-casefile-900">
        Recovery Analytics &amp; Campus Zone Heatmap
      </h1>

      <div className="grid gap-4 sm:grid-cols-4">
        <div className="casefile-card p-4">
          <div className="text-xs text-casefile-500">Total Lost Claims</div>
          <div className="text-2xl font-bold text-casefile-900">{data.total_claims}</div>
        </div>
        <div className="casefile-card p-4">
          <div className="text-xs text-casefile-500">Total Found Reports</div>
          <div className="text-2xl font-bold text-casefile-900">{data.total_found}</div>
        </div>
        <div className="casefile-card p-4">
          <div className="text-xs text-casefile-500">Recovery Rate</div>
          <div className="text-2xl font-bold text-emerald-700">{data.recovery_rate_pct}%</div>
        </div>
        <div className="casefile-card p-4">
          <div className="text-xs text-casefile-500">Flagged Claims</div>
          <div className="text-2xl font-bold text-rose-700">{data.flagged_count}</div>
        </div>
      </div>

      <section className="casefile-card p-6 space-y-3">
        <h2 className="text-lg font-semibold text-casefile-900">Interactive Campus Zone Heatmap</h2>
        <CampusHeatmap zones={data.zone_heatmap} />
      </section>
    </div>
  )
}
