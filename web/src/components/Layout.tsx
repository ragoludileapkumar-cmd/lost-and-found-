import React, { useEffect, useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  Bell,
  FileSearch,
  Globe,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  PackageCheck,
  PlusCircle,
  SearchCheck,
  Settings,
  ShieldAlert,
  ShieldCheck,
  BarChart3,
} from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../contexts/AuthContext'
import { supabase } from '../lib/supabase'
import { StatusBadge } from './StatusBadge'

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { t, i18n } = useTranslation()
  const { user, profile, institution, signOut } = useAuth()
  const navigate = useNavigate()
  const [unreadCount, setUnreadCount] = useState(0)

  useEffect(() => {
    if (!user?.id) {
      setUnreadCount(0)
      return
    }
    const loadUnread = async () => {
      const { count } = await supabase
        .from('notifications')
        .select('id', { count: 'exact', head: true })
        .eq('recipient_id', user.id)
        .eq('read', false)
      setUnreadCount(count || 0)
    }
    loadUnread()

    const channel = supabase
      .channel(`notif-badge-${user.id}`)
      .on(
        'postgres_changes',
        { event: '*', schema: 'public', table: 'notifications', filter: `recipient_id=eq.${user.id}` },
        () => loadUnread()
      )
      .subscribe()

    return () => {
      supabase.removeChannel(channel)
    }
  }, [user?.id])

  const toggleLang = () => {
    const next = i18n.language === 'en' ? 'te' : 'en'
    i18n.changeLanguage(next)
    localStorage.setItem('lfd_lang', next)
  }

  const handleSignOut = async () => {
    await signOut()
    navigate('/')
  }

  const isStaff = profile && (['staff', 'security', 'admin'].includes(profile.role) || profile.is_super_admin)
  const isAdmin = profile && (profile.role === 'admin' || profile.is_super_admin)

  const navCls = ({ isActive }: { isActive: boolean }) =>
    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
      isActive ? 'bg-lantern-100 text-casefile-900' : 'text-casefile-700 hover:bg-casefile-100'
    }`

  return (
    <div className="min-h-screen flex flex-col bg-casefile-50">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-lantern-400 focus:px-4 focus:py-2 focus:text-casefile-900"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-casefile-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <Link to="/" className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-casefile-900 text-lantern-400">
                <FileSearch className="h-5 w-5" aria-hidden="true" />
              </span>
              <div>
                <div className="text-sm font-bold tracking-tight text-casefile-900">
                  {t('appName')}
                </div>
                {institution && (
                  <div className="text-[11px] font-medium text-casefile-600">
                    {institution.name} ({institution.code})
                  </div>
                )}
              </div>
            </Link>
          </div>

          <nav aria-label="Primary" className="flex flex-wrap items-center gap-1">
            {user && (
              <>
                <NavLink to="/dashboard" className={navCls}>
                  <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
                  {t('nav.dashboard')}
                </NavLink>
                <NavLink to="/claims/new" className={navCls}>
                  <PlusCircle className="h-4 w-4" aria-hidden="true" />
                  {t('nav.raiseClaim')}
                </NavLink>
                <NavLink to="/found/new" className={navCls}>
                  <SearchCheck className="h-4 w-4" aria-hidden="true" />
                  {t('nav.helpClaim')}
                </NavLink>
                <NavLink to="/messages" className={navCls}>
                  <MessageSquare className="h-4 w-4" aria-hidden="true" />
                  {t('nav.messages')}
                </NavLink>
                <NavLink to="/notifications" className={navCls}>
                  <Bell className="h-4 w-4" aria-hidden="true" />
                  {t('nav.notifications')}
                  {unreadCount > 0 && (
                    <span className="ml-1 rounded-full bg-lantern-500 px-1.5 py-0.2 text-[10px] font-bold text-casefile-900">
                      {unreadCount}
                    </span>
                  )}
                </NavLink>
                <NavLink to="/analytics" className={navCls}>
                  <BarChart3 className="h-4 w-4" aria-hidden="true" />
                  {t('nav.analytics')}
                </NavLink>
                {isStaff && (
                  <>
                    <NavLink to="/staff" className={navCls}>
                      <ShieldAlert className="h-4 w-4" aria-hidden="true" />
                      {t('nav.staff')}
                    </NavLink>
                    <NavLink to="/inventory" className={navCls}>
                      <PackageCheck className="h-4 w-4" aria-hidden="true" />
                      {t('nav.inventory')}
                    </NavLink>
                  </>
                )}
                {isAdmin && (
                  <>
                    <NavLink to="/admin/verifications" className={navCls}>
                      <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                      {t('nav.verifications')}
                    </NavLink>
                    <NavLink to="/admin/settings" className={navCls}>
                      <Settings className="h-4 w-4" aria-hidden="true" />
                      {t('nav.settings')}
                    </NavLink>
                  </>
                )}
              </>
            )}
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleLang}
              className="btn-secondary px-2.5 py-1.5 text-xs"
              aria-label="Switch Language"
            >
              <Globe className="h-3.5 w-3.5" aria-hidden="true" />
              {i18n.language === 'en' ? 'తెలుగు' : 'EN'}
            </button>

            {user && profile ? (
              <div className="flex items-center gap-2">
                <Link to="/verify-id" title="Verification Status">
                  <StatusBadge status={profile.verification_status} />
                </Link>
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="btn-secondary px-2.5 py-1.5 text-xs"
                  aria-label={t('nav.signOut')}
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            ) : (
              <Link to="/auth" className="btn-primary px-3 py-1.5 text-xs">
                {t('nav.signIn')}
              </Link>
            )}
          </div>
        </div>

        {user && profile && profile.verification_status !== 'verified' && (
          <div className="border-t border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900">
            <div className="mx-auto flex max-w-7xl items-center justify-between gap-2">
              <span>{t('common.verificationGateBanner')}</span>
              <Link to="/verify-id" className="font-semibold underline">
                {t('nav.verifyId')}
              </Link>
            </div>
          </div>
        )}
      </header>

      <main id="main-content" className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
        {children}
      </main>

      <footer className="border-t border-casefile-200 bg-white py-4 text-center text-xs text-casefile-600">
        {t('appName')} · Hack2Skill PromptWars · Zero-Budget Open Stack
      </footer>
    </div>
  )
}
