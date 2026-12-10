import React, { useEffect, useState } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { apiFetch } from '../lib/api'

export const AdminSettingsPage: React.FC = () => {
  const { institution, refreshProfile } = useAuth()
  const [weights, setWeights] = useState({ vec: 0.35, attr: 0.25, cat: 0.15, loc: 0.15, time: 0.1 })
  const [threshold, setThreshold] = useState(5000)
  const [lockout, setLockout] = useState(3)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (institution) {
      setWeights({
        vec: institution.matching_weights?.vec ?? 0.35,
        attr: institution.matching_weights?.attr ?? 0.25,
        cat: institution.matching_weights?.cat ?? 0.15,
        loc: institution.matching_weights?.loc ?? 0.15,
        time: institution.matching_weights?.time ?? 0.1,
      })
      setThreshold(institution.valuable_threshold_inr ?? 5000)
      setLockout(institution.lockout_max_attempts ?? 3)
    }
  }, [institution])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSaved(false)
    try {
      await apiFetch('/api/v1/admin/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          matching_weights: weights,
          valuable_threshold_inr: Number(threshold),
          lockout_max_attempts: Number(lockout),
        }),
      })
      await refreshProfile()
      setSaved(true)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to update settings')
    }
  }

  return (
    <div className="mx-auto max-w-xl casefile-card p-6 space-y-5">
      <h1 className="text-xl font-serif font-bold text-casefile-900">
        Institution Matching &amp; Policy Settings
      </h1>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {error}
        </div>
      )}
      {saved && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
          Settings updated and logged to audit trail.
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-4">
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
          {(['vec', 'attr', 'cat', 'loc', 'time'] as const).map((k) => (
            <div key={k}>
              <label className="block text-xs font-medium uppercase text-casefile-700 mb-1">
                Weight: {k}
              </label>
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                value={weights[k]}
                onChange={(e) => setWeights((prev) => ({ ...prev, [k]: Number(e.target.value) }))}
                className="input-field"
              />
            </div>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">
              Valuable Threshold (INR)
            </label>
            <input
              type="number"
              min="0"
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">
              Max Verification Attempts
            </label>
            <input
              type="number"
              min="1"
              max="10"
              value={lockout}
              onChange={(e) => setLockout(Number(e.target.value))}
              className="input-field"
            />
          </div>
        </div>

        <button type="submit" className="btn-primary">
          Save Settings
        </button>
      </form>
    </div>
  )
}
