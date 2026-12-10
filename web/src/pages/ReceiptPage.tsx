import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { QRCodeSVG } from 'qrcode.react'
import { apiFetch } from '../lib/api'

interface ReceiptData {
  id: string
  receipt_code: string
  token_signature: string
  issued_at: string
  verified_count: number
  payload: Record<string, unknown>
}

export const ReceiptPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const [receipt, setReceipt] = useState<ReceiptData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    apiFetch<{ receipt: ReceiptData }>(`/api/v1/receipts/${id}`)
      .then((res) => setReceipt(res.receipt))
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load receipt'))
  }, [id])

  if (error) return <div className="text-sm text-rose-700">{error}</div>
  if (!receipt) return <div className="text-sm text-casefile-600">Loading receipt...</div>

  const verifyUrl = `${window.location.origin}/verify-receipt/${encodeURIComponent(receipt.token_signature)}`

  return (
    <div className="mx-auto max-w-md casefile-card p-6 text-center space-y-5">
      <h1 className="text-xl font-serif font-bold text-casefile-900">
        Signed Handover Receipt
      </h1>
      <div className="inline-block rounded-xl border border-casefile-200 bg-white p-4">
        <QRCodeSVG value={verifyUrl} size={180} />
      </div>
      <div className="space-y-1 text-sm">
        <div className="font-mono font-bold text-casefile-900">{receipt.receipt_code}</div>
        <div className="text-xs text-casefile-600">
          Issued: {new Date(receipt.issued_at).toLocaleString()}
        </div>
        <div className="text-xs text-casefile-600">
          Verified checks: {receipt.verified_count}
        </div>
      </div>
      <Link
        to={`/verify-receipt/${encodeURIComponent(receipt.token_signature)}`}
        className="btn-lantern w-full"
      >
        Open Verification Page
      </Link>
    </div>
  )
}
