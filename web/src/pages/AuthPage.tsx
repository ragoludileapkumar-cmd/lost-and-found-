import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import type { Institution } from '../lib/types'
import { useAuth } from '../contexts/AuthContext'

export const AuthPage: React.FC = () => {
  const { user, refreshProfile } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [institutions, setInstitutions] = useState<Institution[]>([])
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [institutionId, setInstitutionId] = useState('')
  const [idNumber, setIdNumber] = useState('')
  const [memberType, setMemberType] = useState('student')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (user) navigate('/dashboard')
  }, [user, navigate])

  useEffect(() => {
    supabase
      .from('institutions')
      .select('*')
      .order('name')
      .then(({ data }) => {
        const list = (data as Institution[]) || []
        setInstitutions(list)
        if (list.length > 0) setInstitutionId(list[0].id)
      })
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      if (mode === 'login') {
        const { error: err } = await supabase.auth.signInWithPassword({ email, password })
        if (err) throw err
        await refreshProfile()
        navigate('/dashboard')
      } else {
        const { data, error: err } = await supabase.auth.signUp({
          email,
          password,
          options: { data: { full_name: fullName } },
        })
        if (err) throw err
        if (data.user) {
          const { error: profErr } = await supabase.from('profiles').upsert({
            id: data.user.id,
            full_name: fullName,
            email,
            institution_id: institutionId || null,
            institutional_id_number: idNumber || null,
            member_type: memberType,
            role: 'member',
            verification_status: 'unverified',
          })
          if (profErr) throw profErr
        }
        await refreshProfile()
        navigate('/verify-id')
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-md py-8">
      <div className="casefile-card p-6 space-y-5">
        <div className="flex rounded-lg bg-casefile-100 p-1">
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`flex-1 rounded-md py-2 text-sm font-medium ${
              mode === 'login' ? 'bg-white shadow-sm text-casefile-900' : 'text-casefile-600'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`flex-1 rounded-md py-2 text-sm font-medium ${
              mode === 'register' ? 'bg-white shadow-sm text-casefile-900' : 'text-casefile-600'
            }`}
          >
            Register
          </button>
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <>
              <div>
                <label className="block text-xs font-medium text-casefile-700 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="input-field"
                  placeholder="Ananya Rao"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-casefile-700 mb-1">Institution</label>
                <select
                  value={institutionId}
                  onChange={(e) => setInstitutionId(e.target.value)}
                  className="input-field"
                  required
                >
                  {institutions.map((inst) => (
                    <option key={inst.id} value={inst.id}>
                      {inst.name} ({inst.code})
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-casefile-700 mb-1">Institutional ID #</label>
                  <input
                    type="text"
                    required
                    value={idNumber}
                    onChange={(e) => setIdNumber(e.target.value)}
                    className="input-field"
                    placeholder="DIT2024CS042"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-casefile-700 mb-1">Member Type</label>
                  <select
                    value={memberType}
                    onChange={(e) => setMemberType(e.target.value)}
                    className="input-field"
                  >
                    <option value="student">Student</option>
                    <option value="faculty">Faculty</option>
                    <option value="staff">Staff</option>
                  </select>
                </div>
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input-field"
              placeholder="ananya.student@dit.edu.in"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-casefile-700 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-field"
            />
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? 'Processing...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>
      </div>
    </div>
  )
}
