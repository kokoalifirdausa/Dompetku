import { useState } from 'react'
import { Lock } from 'lucide-react'
import { useApp } from '../context/AppContext'

export function LoginPage() {
  const { login } = useApp()
  const [pin, setPin] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!pin.trim()) {
      setError('Masukkan PIN terlebih dahulu.')
      return
    }
    setError(null)
    setLoading(true)
    try {
      await login(pin.trim())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal masuk. Coba lagi.')
      setPin('')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-bg px-4">
      <div className="pointer-events-none absolute -left-24 -top-24 h-80 w-80 rounded-full bg-income/10 blur-3xl" aria-hidden="true" />
      <div className="pointer-events-none absolute -bottom-24 -right-24 h-80 w-80 rounded-full bg-accent/10 blur-3xl" aria-hidden="true" />
      <div className="card-surface relative w-full max-w-sm rounded-3xl p-8 backdrop-blur-xl">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3.5 flex h-14 w-14 items-center justify-center rounded-2xl bg-accent text-2xl font-extrabold text-accent-text shadow-[0_10px_28px_-8px_rgba(99,102,241,0.65)]">
            R
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight">Receh</h1>
          <p className="mt-1.5 text-sm text-muted">Masukkan PIN untuk membuka dashboard pribadi</p>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-sm text-danger">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="pin-input" className="mb-1.5 block text-xs font-semibold text-muted">
              PIN Akses
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
              <input
                id="pin-input"
                type="password"
                inputMode="numeric"
                autoComplete="current-password"
                autoFocus
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                placeholder="••••••"
                className="w-full rounded-xl border border-border bg-bg py-2.5 pl-10 pr-4 text-center text-lg font-bold tracking-[0.35em] text-text outline-none focus:border-accent"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-accent py-2.5 text-sm font-bold text-accent-text transition hover:bg-accent-hover disabled:opacity-60"
          >
            {loading ? 'Memeriksa...' : 'Masuk'}
          </button>
        </form>
      </div>
    </div>
  )
}
