import React from 'react'
import { Sparkles, FlaskConical } from 'lucide-react'
import { useTranslation } from 'react-i18next'

export const DemoBadge: React.FC<{ isDemo?: boolean }> = ({ isDemo = true }) => {
  const { t } = useTranslation()
  if (isDemo) {
    return (
      <span
        className="inline-flex items-center gap-1 rounded-full border border-lantern-300 bg-lantern-100 px-2.5 py-0.5 text-xs font-medium text-lantern-900"
        title="Generated in deterministic Demo Mode (GEMINI_API_KEY not configured)"
      >
        <FlaskConical className="h-3 w-3" aria-hidden="true" />
        {t('badges.demo')}
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
      <Sparkles className="h-3 w-3" aria-hidden="true" />
      {t('badges.gemini')}
    </span>
  )
}
