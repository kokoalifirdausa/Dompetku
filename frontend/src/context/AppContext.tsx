import React, { createContext, useContext, useEffect, useState } from 'react'
import { apiFetch, setUnauthorizedHandler } from '../api/client'

interface AppContextValue {
  authenticated: boolean
  authChecked: boolean
  login: (pin: string) => Promise<void>
  logout: () => Promise<void>
  privacyMode: boolean
  togglePrivacy: () => void
  theme: 'dark' | 'light'
  toggleTheme: () => void
}

const AppContext = createContext<AppContextValue | null>(null)

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [authenticated, setAuthenticated] = useState(false)
  const [authChecked, setAuthChecked] = useState(false)
  const [privacyMode, setPrivacyMode] = useState<boolean>(
    () => localStorage.getItem('receh_privacy') === '1',
  )
  const [theme, setTheme] = useState<'dark' | 'light'>(() =>
    localStorage.getItem('receh_theme') === 'light' ? 'light' : 'dark',
  )

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('receh_theme', theme)
  }, [theme])

  useEffect(() => {
    localStorage.setItem('receh_privacy', privacyMode ? '1' : '0')
  }, [privacyMode])

  useEffect(() => {
    setUnauthorizedHandler(() => setAuthenticated(false))
    apiFetch<{ authenticated: boolean }>('/api/auth/me')
      .then((res) => setAuthenticated(Boolean(res.authenticated)))
      .catch(() => setAuthenticated(false))
      .finally(() => setAuthChecked(true))
  }, [])

  const login = async (pin: string) => {
    await apiFetch('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ pin }),
    })
    setAuthenticated(true)
  }

  const logout = async () => {
    try {
      await apiFetch('/api/auth/logout', { method: 'POST' })
    } finally {
      setAuthenticated(false)
    }
  }

  return (
    <AppContext.Provider
      value={{
        authenticated,
        authChecked,
        login,
        logout,
        privacyMode,
        togglePrivacy: () => setPrivacyMode((p) => !p),
        theme,
        toggleTheme: () => setTheme((t) => (t === 'dark' ? 'light' : 'dark')),
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp harus dipakai di dalam AppProvider')
  return ctx
}
