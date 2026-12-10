import { supabase } from './supabase'

const isCombinedHost =
  typeof window !== 'undefined' &&
  (window.location.port === '8000' || window.location.hostname.endsWith('.loca.lt'))

const AGENT_API_URL = isCombinedHost
  ? ''
  : (import.meta.env.VITE_AGENT_API_URL as string) || 'http://127.0.0.1:8000'

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const { data } = await supabase.auth.getSession()
  const token = data.session?.access_token

  const headers = new Headers(options.headers || {})
  if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const resp = await fetch(`${AGENT_API_URL}${path}`, {
    ...options,
    headers,
  })

  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`
    try {
      const errBody = await resp.json()
      if (errBody?.detail) {
        detail = typeof errBody.detail === 'string' ? errBody.detail : JSON.stringify(errBody.detail)
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(detail)
  }

  return resp.json() as Promise<T>
}
