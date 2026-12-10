import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { PlusCircle, Search, SearchCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../contexts/AuthContext'
import { apiFetch } from '../lib/api'
import type { FoundReportPublic, LostClaim } from '../lib/types'
import { StatusBadge } from '../components/StatusBadge'
import { DemoBadge } from '../components/DemoBadge'

export const DashboardPage: React.FC = () => {
  const { t } = useTranslation()
  const { profile } = useAuth()
  const [claims, setClaims] = useState<LostClaim[]>([])
  const [found, setFound] = useState<FoundReportPublic[]>([])
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const isVerified = profile?.verification_status === 'verified'

  const loadData = useCallback(async () => {
    if (!isVerified) {
      setLoading(false)
      return
    }
    setLoading(true)
    setError(null)
    try {
      const params = new URLSearchParams()
      if (search) params.set('q', search)
      if (category) params.set('category', category)
      const qs = params.toString() ? `?${params.toString()}` : ''
      const [cRes, fRes] = await Promise.all([
        apiFetch<{ items: LostClaim[] }>(`/api/v1/claims${qs}`),
        apiFetch<{ items: FoundReportPublic[] }>(`/api/v1/found${qs}`),
      ])
      setClaims(cRes.items)
      setFound(fRes.items)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard')
    } finally {
      setLoading(false)
    }
  }, [isVerified, search, category])

  useEffect(() => {
    loadData()
  }, [loadData])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-serif font-bold text-casefile-900">
            {t('nav.dashboard')}
          </h1>
          <p className="text-sm text-casefile-600">
            Welcome back, {profile?.full_name} ({profile?.role})
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/claims/new" className="btn-lantern">
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            {t('nav.raiseClaim')}
          </Link>
          <Link to="/found/new" className="btn-primary">
            <SearchCheck className="h-4 w-4" aria-hidden="true" />
            {t('nav.helpClaim')}
          </Link>
        </div>
      </div>

      {!isVerified ? (
        <div className="casefile-card p-6 text-center space-y-3">
          <p className="text-sm text-casefile-700">{t('common.verificationGateBanner')}</p>
          <Link to="/verify-id" className="btn-primary">
            {t('nav.verifyId')}
          </Link>
        </div>
      ) : (
        <>
          <div className="casefile-card p-4 flex flex-wrap gap-3 items-center">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-casefile-400" aria-hidden="true" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && loadData()}
                placeholder={t('common.searchPlaceholder')}
                className="input-field pl-9"
              />
            </div>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="input-field w-48"
              aria-label={t('forms.category')}
            >
              <option value="">All Categories</option>
              <option value="electronics">{t('categories.electronics')}</option>
              <option value="accessories">{t('categories.accessories')}</option>
              <option value="bags">{t('categories.bags')}</option>
              <option value="id_documents">{t('categories.id_documents')}</option>
              <option value="wallets_cards">{t('categories.wallets_cards')}</option>
              <option value="keys">{t('categories.keys')}</option>
              <option value="books_stationery">{t('categories.books_stationery')}</option>
              <option value="other">{t('categories.other')}</option>
            </select>
            <button type="button" onClick={loadData} className="btn-secondary">
              Search
            </button>
          </div>

          {error && (
            <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {error}
            </div>
          )}

          {loading ? (
            <div className="text-sm text-casefile-600">{t('common.loading')}</div>
          ) : (
            <div className="grid gap-6 lg:grid-cols-2">
              <section className="casefile-card p-5 space-y-4">
                <h2 className="text-lg font-semibold text-casefile-900">Lost Claims ({claims.length})</h2>
                {claims.length === 0 ? (
                  <p className="text-sm text-casefile-500">{t('common.empty')}</p>
                ) : (
                  <div className="space-y-3">
                    {claims.map((c) => (
                      <Link
                        key={c.id}
                        to={`/claims/${c.id}`}
                        className="block rounded-lg border border-casefile-200 p-3.5 hover:border-lantern-400 transition-colors"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-casefile-900">{c.title}</span>
                          <div className="flex items-center gap-1.5">
                            <StatusBadge status={c.status} />
                            <DemoBadge isDemo={c.is_demo} />
                          </div>
                        </div>
                        <p className="mt-1 text-xs text-casefile-600 line-clamp-2">{c.description}</p>
                      </Link>
                    ))}
                  </div>
                )}
              </section>

              <section className="casefile-card p-5 space-y-4">
                <h2 className="text-lg font-semibold text-casefile-900">Found Reports ({found.length})</h2>
                {found.length === 0 ? (
                  <p className="text-sm text-casefile-500">{t('common.empty')}</p>
                ) : (
                  <div className="space-y-3">
                    {found.map((f) => (
                      <div key={f.id} className="rounded-lg border border-casefile-200 p-3.5 space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-casefile-900">{f.title}</span>
                          <div className="flex items-center gap-1.5">
                            <StatusBadge status={f.status} />
                            <DemoBadge isDemo={f.is_demo} />
                          </div>
                        </div>
                        <p className="text-xs text-casefile-600">{f.public_description}</p>
                        {f.inventory_code && (
                          <p className="text-[11px] font-mono text-casefile-500">Code: {f.inventory_code}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </div>
          )}
        </>
      )}
    </div>
  )
}
