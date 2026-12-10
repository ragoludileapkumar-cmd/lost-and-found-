import React from 'react'
import { Link } from 'react-router-dom'
import { ShieldCheck, Sparkles, Lock, ArrowRight } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../contexts/AuthContext'

export const LandingPage: React.FC = () => {
  const { t } = useTranslation()
  const { user, profile } = useAuth()

  const raisePath = !user ? '/auth' : profile?.verification_status === 'verified' ? '/claims/new' : '/verify-id'
  const helpPath = !user ? '/auth' : profile?.verification_status === 'verified' ? '/found/new' : '/verify-id'

  return (
    <div className="space-y-10 py-6">
      <section className="casefile-card overflow-hidden bg-gradient-to-br from-casefile-900 via-casefile-800 to-casefile-900 p-8 md:p-12 text-white">
        <div className="max-w-3xl space-y-5">
          <span className="inline-flex items-center gap-2 rounded-full bg-lantern-500/20 px-3 py-1 text-xs font-semibold text-lantern-300 border border-lantern-400/30">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Casefile &amp; Lantern · Multi-Agent Lost &amp; Found
          </span>
          <h1 className="text-3xl md:text-5xl font-serif font-bold tracking-tight text-white">
            {t('landing.heroTitle')}
          </h1>
          <p className="text-base md:text-lg text-casefile-200 leading-relaxed">
            {t('landing.heroSubtitle')}
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link to={raisePath} className="btn-lantern">
              {t('landing.ctaRaise')}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link to={helpPath} className="btn-secondary bg-white/10 text-white border-white/25 hover:bg-white/20">
              {t('landing.ctaHelp')}
            </Link>
            {!user && (
              <Link to="/auth" className="btn-secondary bg-transparent text-lantern-300 border-lantern-400/40 hover:bg-white/10">
                {t('nav.signIn')}
              </Link>
            )}
          </div>
        </div>
      </section>

      <section className="grid gap-6 md:grid-cols-3">
        <article className="casefile-card p-6 space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-lantern-100 text-lantern-800">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-lg font-semibold text-casefile-900">{t('landing.feature1Title')}</h2>
          <p className="text-sm text-casefile-600">{t('landing.feature1Desc')}</p>
        </article>

        <article className="casefile-card p-6 space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-lantern-100 text-lantern-800">
            <Sparkles className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-lg font-semibold text-casefile-900">{t('landing.feature2Title')}</h2>
          <p className="text-sm text-casefile-600">{t('landing.feature2Desc')}</p>
        </article>

        <article className="casefile-card p-6 space-y-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-lantern-100 text-lantern-800">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-lg font-semibold text-casefile-900">{t('landing.feature3Title')}</h2>
          <p className="text-sm text-casefile-600">{t('landing.feature3Desc')}</p>
        </article>
      </section>
    </div>
  )
}
