import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell, Mail } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { supabase } from '../lib/supabase'
import { DemoBadge } from '../components/DemoBadge'

interface NotifRow {
  id: string
  title: string
  body: string
  link_path: string
  read: boolean
  is_demo: boolean
  created_at: string
}

interface OutboxRow {
  id: string
  recipient_email: string
  subject: string
  body: string
  delivery_mode: string
  status: string
  created_at: string
}

export const NotificationsPage: React.FC = () => {
  const { user } = useAuth()
  const [notifs, setNotifs] = useState<NotifRow[]>([])
  const [outbox, setOutbox] = useState<OutboxRow[]>([])

  const load = useCallback(async () => {
    if (!user?.id) return
    const [{ data: n }, { data: e }] = await Promise.all([
      supabase
        .from('notifications')
        .select('*')
        .eq('recipient_id', user.id)
        .order('created_at', { ascending: false }),
      supabase.from('email_outbox').select('*').order('created_at', { ascending: false }).limit(30),
    ])
    setNotifs((n as NotifRow[]) || [])
    setOutbox((e as OutboxRow[]) || [])
  }, [user?.id])

  useEffect(() => {
    load()
  }, [load])

  const markRead = async (id: string) => {
    await supabase.from('notifications').update({ read: true }).eq('id', id)
    load()
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="casefile-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Bell className="h-5 w-5 text-lantern-700" aria-hidden="true" />
          <h1 className="text-lg font-bold text-casefile-900">In-App Notifications</h1>
        </div>
        {notifs.length === 0 ? (
          <p className="text-sm text-casefile-500">No notifications yet.</p>
        ) : (
          <div className="space-y-3">
            {notifs.map((n) => (
              <div
                key={n.id}
                className={`rounded-lg border p-3.5 space-y-1 ${
                  n.read ? 'border-casefile-200 bg-white' : 'border-lantern-300 bg-lantern-50'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm text-casefile-900">{n.title}</span>
                  <DemoBadge isDemo={n.is_demo} />
                </div>
                <p className="text-xs text-casefile-700">{n.body}</p>
                <div className="flex items-center justify-between pt-1 text-xs">
                  <Link to={n.link_path} className="font-medium text-lantern-800 underline">
                    Open case
                  </Link>
                  {!n.read && (
                    <button type="button" onClick={() => markRead(n.id)} className="text-casefile-600 underline">
                      Mark read
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="casefile-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Mail className="h-5 w-5 text-lantern-700" aria-hidden="true" />
          <h2 className="text-lg font-bold text-casefile-900">Email Outbox Log</h2>
        </div>
        {outbox.length === 0 ? (
          <p className="text-sm text-casefile-500">No email outbox entries yet.</p>
        ) : (
          <div className="space-y-3">
            {outbox.map((em) => (
              <div key={em.id} className="rounded-lg border border-casefile-200 p-3.5 space-y-1 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-casefile-900">{em.subject}</span>
                  <span className="rounded bg-casefile-100 px-2 py-0.5 font-mono text-[11px]">
                    {em.status}
                  </span>
                </div>
                <div className="text-casefile-600">To: {em.recipient_email}</div>
                <p className="text-casefile-700">{em.body}</p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
