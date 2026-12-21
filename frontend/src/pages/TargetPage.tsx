import { useCallback, useEffect, useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { SavingsGoal } from '../types'
import { formatRupiah, formatShortDate } from '../utils/format'

interface TargetPageProps {
  onChanged: () => void
}

export function TargetPage({ onChanged }: TargetPageProps) {
  const { privacyMode } = useApp()
  const [goals, setGoals] = useState<SavingsGoal[]>([])
  const [name, setName] = useState('')
  const [targetAmount, setTargetAmount] = useState('')
  const [deadline, setDeadline] = useState('')
  const [depositMap, setDepositMap] = useState<Record<number, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const loadGoals = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiFetch<SavingsGoal[]>('/api/savings-goals')
      setGoals(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat target tabungan.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadGoals()
  }, [loadGoals])

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    const target = Number(targetAmount.replace(/\D/g, ''))
    if (!name.trim() || target <= 0) {
      setError('Isi nama target dan nominal > 0.')
      return
    }
    try {
      await apiFetch('/api/savings-goals', {
        method: 'POST',
        body: JSON.stringify({
          name: name.trim(),
          target_amount: target,
          current_amount: 0,
          deadline: deadline || null,
        }),
      })
      setName('')
      setTargetAmount('')
      setDeadline('')
      loadGoals()
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menambah target.')
    }
  }

  const handleDeposit = async (goal: SavingsGoal) => {
    const addVal = Number((depositMap[goal.id] || '').replace(/\D/g, ''))
    if (addVal <= 0) return
    try {
      await apiFetch(`/api/savings-goals/${goal.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ current_amount: goal.current_amount + addVal }),
      })
      setDepositMap((prev) => ({ ...prev, [goal.id]: '' }))
      loadGoals()
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menambah setoran.')
    }
  }

  const handleDelete = async (id: number) => {
    try {
      await apiFetch(`/api/savings-goals/${id}`, { method: 'DELETE' })
      loadGoals()
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus target.')
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Target Tabungan</h1>
        <p className="mt-0.5 text-sm text-muted">
          Tentukan tujuan menabung dan catat setoranmu sedikit demi sedikit.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <form onSubmit={handleAdd} className="card-surface rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold">Tambah Target Baru</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Nama target (mis. Dana Darurat)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <input
            type="text"
            inputMode="numeric"
            required
            value={targetAmount}
            onChange={(e) => setTargetAmount(e.target.value.replace(/\D/g, ''))}
            placeholder="Target nominal (Rp)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm tabular-nums text-text outline-none focus:border-accent"
          />
          <input
            type="date"
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <button
            type="submit"
            className="flex items-center justify-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" /> Tambah Target
          </button>
        </div>
      </form>

      {loading && goals.length === 0 ? (
        <div className="card-surface rounded-2xl p-8 text-center text-sm text-muted">
          Memuat target tabungan...
        </div>
      ) : goals.length === 0 ? (
        <div className="card-surface rounded-2xl p-10 text-center text-sm text-muted">
          Belum ada target tabungan.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {goals.map((g) => (
            <div key={g.id} className="card-surface card-surface-interactive rounded-2xl p-5 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-bold">{g.name}</h3>
                  {g.deadline && (
                    <p className="text-xs text-muted">Tenggat: {formatShortDate(g.deadline)}</p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => handleDelete(g.id)}
                  className="rounded-lg p-1.5 text-muted hover:bg-danger/10 hover:text-danger"
                  title="Hapus target"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="font-bold tabular-nums">
                    {formatRupiah(g.current_amount, privacyMode)}
                  </span>
                  <span className="text-muted tabular-nums">
                    {formatRupiah(g.target_amount, privacyMode)} ({g.percent.toFixed(0)}%)
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface-elevated">
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{
                      width: `${Math.min(g.percent, 100)}%`,
                      backgroundColor: g.color || 'var(--income)',
                    }}
                  />
                </div>
              </div>

              <div className="flex gap-2 pt-1">
                <input
                  type="text"
                  inputMode="numeric"
                  value={depositMap[g.id] || ''}
                  onChange={(e) =>
                    setDepositMap((prev) => ({
                      ...prev,
                      [g.id]: e.target.value.replace(/\D/g, ''),
                    }))
                  }
                  placeholder="Nominal setor (Rp)"
                  className="w-full rounded-xl border border-border bg-bg px-3 py-1.5 text-xs tabular-nums text-text outline-none focus:border-accent"
                />
                <button
                  type="button"
                  onClick={() => handleDeposit(g)}
                  className="shrink-0 rounded-xl bg-accent px-3.5 py-1.5 text-xs font-bold text-accent-text hover:bg-accent-hover"
                >
                  Setor
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
