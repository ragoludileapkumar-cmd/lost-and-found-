import React, { useEffect, useState } from 'react'
import { Send } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { apiFetch } from '../lib/api'
import { supabase } from '../lib/supabase'

interface MessageRow {
  id: string
  body: string
  created_at: string
  sender_id: string
  profiles?: { full_name: string; role: string }
}

export const MessagesPage: React.FC = () => {
  const { profile } = useAuth()
  const [messages, setMessages] = useState<MessageRow[]>([])
  const [body, setBody] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    try {
      const res = await apiFetch<{ items: MessageRow[] }>('/api/v1/messages')
      setMessages(res.items)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load messages')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    if (!profile?.institution_id) return
    const ch = supabase
      .channel(`messages-${profile.institution_id}`)
      .on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'messages' }, () => load())
      .subscribe()
    return () => {
      supabase.removeChannel(ch)
    }
  }, [profile?.institution_id])

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!body.trim()) return
    setError(null)
    try {
      await apiFetch('/api/v1/messages', {
        method: 'POST',
        body: JSON.stringify({ body }),
      })
      setBody('')
      await load()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to send message')
    }
  }

  return (
    <div className="mx-auto max-w-3xl casefile-card p-6 space-y-4">
      <h1 className="text-xl font-serif font-bold text-casefile-900">Casefile Messages</h1>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-casefile-500">Loading messages...</p>
      ) : messages.length === 0 ? (
        <p className="text-sm text-casefile-500">No messages in your institution yet.</p>
      ) : (
        <div className="space-y-3 max-h-[55vh] overflow-y-auto pr-1">
          {messages.map((m) => (
            <div key={m.id} className="rounded-lg border border-casefile-200 bg-casefile-50 p-3">
              <div className="flex items-center justify-between text-xs text-casefile-600 mb-1">
                <span className="font-semibold text-casefile-900">
                  {m.profiles?.full_name || 'Member'} ({m.profiles?.role || 'member'})
                </span>
                <span>{new Date(m.created_at).toLocaleString()}</span>
              </div>
              <p className="text-sm text-casefile-800">{m.body}</p>
            </div>
          ))}
        </div>
      )}

      <form onSubmit={handleSend} className="flex gap-2 pt-2">
        <input
          type="text"
          value={body}
          onChange={(e) => setBody(e.target.value)}
          placeholder="Write a message (sanitized by Communication Agent)..."
          className="input-field flex-1"
        />
        <button type="submit" className="btn-primary">
          <Send className="h-4 w-4" aria-hidden="true" />
          Send
        </button>
      </form>
    </div>
  )
}
