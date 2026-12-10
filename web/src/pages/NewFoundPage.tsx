import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Lock } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../contexts/AuthContext'
import { supabase } from '../lib/supabase'
import { apiFetch } from '../lib/api'
import type { CampusZone } from '../lib/types'

export const NewFoundPage: React.FC = () => {
  const { t } = useTranslation()
  const { profile } = useAuth()
  const navigate = useNavigate()
  const [zones, setZones] = useState<CampusZone[]>([])
  const [title, setTitle] = useState('')
  const [publicDescription, setPublicDescription] = useState('')
  const [privateDetails, setPrivateDetails] = useState('')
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

      await apiFetch('/api/v1/found', {
        method: 'POST',
        body: JSON.stringify({
          title,
          public_description: publicDescription,
          private_identifying_details: privateDetails,
          category,
          zone_id: zoneId || null,
          location_detail: locationDetail,
          photo_paths: photoPaths,
          is_valuable: isValuable,
          estimated_value_inr: estimatedValue ? Number(estimatedValue) : null,
        }),
      })
      navigate('/dashboard')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to submit found report')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <div className="casefile-card p-6 space-y-5">
        <h1 className="text-xl font-serif font-bold text-casefile-900">{t('nav.helpClaim')}</h1>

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
              placeholder="Blue Laptop Sleeve with Charger"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">
              {t('forms.publicDescription')}
            </label>
            <textarea
              required
              rows={3}
              value={publicDescription}
              onChange={(e) => setPublicDescription(e.target.value)}
              className="input-field"
            />
          </div>

          <div className="rounded-lg border border-lantern-300 bg-lantern-50 p-4 space-y-2">
            <label className="flex items-center gap-1.5 text-xs font-semibold text-lantern-900">
              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              {t('forms.privateDetails')}
            </label>
            <p className="text-[11px] text-lantern-800">{t('forms.privateHint')}</p>
            <textarea
              required
              rows={2}
              value={privateDetails}
              onChange={(e) => setPrivateDetails(e.target.value)}
              className="input-field bg-white"
              placeholder="White rocket sticker inside pocket, Dell 65W charger serial ending 4921"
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

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? 'Logging & Running Reverse Match...' : t('forms.submitFound')}
          </button>
        </form>
      </div>
    </div>
  )
}
