import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../contexts/AuthContext'
import { supabase } from '../lib/supabase'
import { apiFetch } from '../lib/api'
import type { CampusZone } from '../lib/types'
import { VoiceInputButton } from '../components/VoiceInputButton'

export const NewClaimPage: React.FC = () => {
  const { t } = useTranslation()
  const { profile } = useAuth()
  const navigate = useNavigate()
  const [zones, setZones] = useState<CampusZone[]>([])
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState('electronics')
  const [zoneId, setZoneId] = useState('')
  const [locationDetail, setLocationDetail] = useState('')
  const [estimatedValue, setEstimatedValue] = useState('')
  const [isValuable, setIsValuable] = useState(false)
  const [files, setFiles] = useState<FileList | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!profile?.institution_id) return
    supabase
      .from('campus_zones')
      .select('*')
      .eq('institution_id', profile.institution_id)
      .order('name')
      .then(({ data }) => {
        const list = (data as CampusZone[]) || []
        setZones(list)
        if (list.length > 0) setZoneId(list[0].id)
      })
  }, [profile?.institution_id])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!profile?.institution_id) return
    setError(null)
    setSubmitting(true)
    try {
      const photoPaths: string[] = []
      if (files) {
        for (const f of Array.from(files)) {
          const path = `${profile.institution_id}/${Date.now()}-${f.name}`
          const { error: upErr } = await supabase.storage.from('item-photos').upload(path, f)
          if (upErr) throw upErr
          photoPaths.push(path)
        }
      }

      const res = await apiFetch<{ claim: { id: string } }>('/api/v1/claims', {
        method: 'POST',
        body: JSON.stringify({
          title,
          description,
          category,
          zone_id: zoneId || null,
          location_detail: locationDetail,
          photo_paths: photoPaths,
          is_valuable: isValuable,
          estimated_value_inr: estimatedValue ? Number(estimatedValue) : null,
        }),
      })
      navigate(`/claims/${res.claim.id}`)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to submit claim')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <div className="casefile-card p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-serif font-bold text-casefile-900">{t('nav.raiseClaim')}</h1>
          <VoiceInputButton
            onTranscript={(txt) => setDescription((prev) => (prev ? `${prev} ${txt}` : txt))}
          />
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">{t('forms.title')}</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="input-field"
              placeholder="Navy Blue Dell Laptop Sleeve"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">{t('forms.description')}</label>
            <textarea
              required
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="input-field"
              placeholder="Describe color, brand, stickers, or where you last saw it..."
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-casefile-700 mb-1">{t('forms.category')}</label>
              <select value={category} onChange={(e) => setCategory(e.target.value)} className="input-field">
                <option value="electronics">{t('categories.electronics')}</option>
                <option value="accessories">{t('categories.accessories')}</option>
                <option value="bags">{t('categories.bags')}</option>
                <option value="id_documents">{t('categories.id_documents')}</option>
                <option value="wallets_cards">{t('categories.wallets_cards')}</option>
                <option value="cash_cards">{t('categories.cash_cards')}</option>
                <option value="keys">{t('categories.keys')}</option>
                <option value="books_stationery">{t('categories.books_stationery')}</option>
                <option value="jewelry">{t('categories.jewelry')}</option>
                <option value="clothing">{t('categories.clothing')}</option>
                <option value="other">{t('categories.other')}</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-casefile-700 mb-1">{t('forms.zone')}</label>
              <select value={zoneId} onChange={(e) => setZoneId(e.target.value)} className="input-field">
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.name} ({z.code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-casefile-700 mb-1">{t('forms.locationDetail')}</label>
              <input
                type="text"
                value={locationDetail}
                onChange={(e) => setLocationDetail(e.target.value)}
                className="input-field"
                placeholder="2nd Floor Reading Table 4"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-casefile-700 mb-1">{t('forms.estimatedValue')}</label>
              <input
                type="number"
                min={0}
                value={estimatedValue}
                onChange={(e) => setEstimatedValue(e.target.value)}
                className="input-field"
                placeholder="6500"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-casefile-700">
            <input
              type="checkbox"
              checked={isValuable}
              onChange={(e) => setIsValuable(e.target.checked)}
              className="rounded border-casefile-300"
            />
            {t('forms.isValuable')}
          </label>

          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">{t('forms.photos')}</label>
            <input
              type="file"
              accept="image/*"
              multiple
              onChange={(e) => setFiles(e.target.files)}
              className="input-field"
            />
          </div>

          <button type="submit" disabled={submitting} className="btn-lantern w-full">
            {submitting ? 'Investigating & Matching...' : t('forms.submitClaim')}
          </button>
        </form>
      </div>
    </div>
  )
}
