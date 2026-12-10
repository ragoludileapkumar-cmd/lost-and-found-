import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { CheckCircle2, XCircle } from 'lucide-react'
import { apiFetch } from '../lib/api'

interface VerifyResponse {
  valid: boolean
  reason?: string
  receipt?: {
    receipt_code: string
    issued_at: string
    verified_count: number
  }
  institution?: {
    name: string
    code: string
  }
}

export const VerifyReceiptPage: React.FC = () => {
  const { token } = useParams<{ token: string }>()
  const [res, setRes] = useState<VerifyResponse | null>(null)

  useEffect(() => {
    if (!token) return
    apiFetch<VerifyResponse>(`/api/v1/receipts/verify/${encodeURIComponent(token)}`)
      .then(setRes)
      .catch((err) => setRes({ valid: false, reason: err instanceof Error ? err.message : 'Verification failed' }))
  }, [token])

  if (!res) return <div className="text-sm text-casefile-600">Verifying cryptographic signature...</div>

  return (
    <div className="mx-auto max-w-md casefile-card p-6 text-center space-y-4">
      {res.valid ? (
        <>
          <CheckCircle2 className="mx-auto h-12 w-12 text-emerald-600" aria-hidden="true" />
          <h1 className="text-xl font-serif font-bold text-emerald-900">Authentic Handover Receipt</h1>
          <p className="text-sm text-casefile-700">
            Issued by <strong>{res.institution?.name}</strong> ({res.institution?.code})
          </p>
          <div className="rounded-lg bg-casefile-50 p-3 text-xs font-mono space-y-1">
            <div>Code: {res.receipt?.receipt_code}</div>
            <div>Issued: {res.receipt?.issued_at}</div>
            <div>Verification count: {res.receipt?.verified_count}</div>
          </div>
        </>
      ) : (
        <>
          <XCircle className="mx-auto h-12 w-12 text-rose-600" aria-hidden="true" />
          <h1 className="text-xl font-serif font-bold text-rose-900">Invalid Receipt</h1>
          <p className="text-sm text-rose-700">{res.reason || 'Signature verification failed.'}</p>
        </>
      )}
    </div>
  )
}
