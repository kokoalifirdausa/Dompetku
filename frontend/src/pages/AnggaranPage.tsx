import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, Plus, Trash2 } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { Category } from '../types'
import { formatRupiah } from '../utils/format'

interface BudgetItem {
  id: number
  category_id: number
  category_name: string | null
  category_color: string | null
  monthly_limit: number
  spent: number
  percent: number
}

interface AnggaranPageProps {
  categories: Category[]
  refreshKey: number
}

export function AnggaranPage({ categories, refreshKey }: AnggaranPageProps) {
  const { privacyMode } = useApp()
  const [budgets, setBudgets] = useState<BudgetItem[]>([])
  const [categoryId, setCategoryId] = useState<number | ''>('')
  const [monthlyLimit, setMonthlyLimit] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const expenseCats = categories.filter((c) => c.type === 'keluar')

  const loadBudgets = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiFetch<BudgetItem[]>('/api/budgets')
      setBudgets(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat anggaran.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadBudgets()
  }, [loadBudgets, refreshKey])

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    const limit = Number(monthlyLimit.replace(/\D/g, ''))
    if (!categoryId || limit <= 0) {
      setError('Pilih kategori dan masukkan batas anggaran > 0.')
      return
    }
    try {
      await apiFetch('/api/budgets', {
        method: 'POST',
        body: JSON.stringify({ category_id: Number(categoryId), monthly_limit: limit }),
      })
      setMonthlyLimit('')
      setCategoryId('')
      loadBudgets()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menambahkan anggaran.')
    }
  }

  const handleDelete = async (id: number) => {
    try {
      await apiFetch(`/api/budgets/${id}`, { method: 'DELETE' })
      loadBudgets()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus anggaran.')
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Anggaran Bulanan</h1>
        <p className="mt-0.5 text-sm text-muted">
          Pantau batas pengeluaran per kategori. Warna otomatis berubah di 80% dan 100%.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <form onSubmit={handleAdd} className="card-surface rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold">Tambah Anggaran Kategori</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <select
            required
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value ? Number(e.target.value) : '')}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="">Pilih kategori pengeluaran</option>
            {expenseCats.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <input
            type="text"
            inputMode="numeric"
            required
            value={monthlyLimit}
            onChange={(e) => setMonthlyLimit(e.target.value.replace(/\D/g, ''))}
            placeholder="Batas bulanan (Rp)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm tabular-nums text-text outline-none focus:border-accent"
          />
          <button
            type="submit"
            className="flex items-center justify-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" /> Simpan Anggaran
          </button>
        </div>
      </form>

      {loading && budgets.length === 0 ? (
        <div className="card-surface rounded-2xl p-8 text-center text-sm text-muted">
          Memuat anggaran...
        </div>
      ) : budgets.length === 0 ? (
        <div className="card-surface rounded-2xl p-10 text-center text-sm text-muted">
          Belum ada anggaran bulanan. Tambahkan batas pertama untuk mulai memantau pengeluaran.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {budgets.map((b) => {
            const isOver = b.percent >= 100
            const isWarn = b.percent >= 80 && !isOver
            const barColor = isOver ? 'var(--danger)' : isWarn ? 'var(--expense)' : 'var(--income)'
            return (
              <div key={b.id} className="card-surface card-surface-interactive rounded-2xl p-5">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2">
                    <span
                      className="h-3 w-3 rounded-full"
                      style={{ backgroundColor: b.category_color || '#6366f1' }}
                    />
                    <span className="font-bold">{b.category_name}</span>
                    {(isOver || isWarn) && (
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          isOver ? 'bg-danger/15 text-danger' : 'bg-expense/15 text-expense'
                        }`}
                      >
                        <AlertTriangle className="h-3 w-3" />
                        {isOver ? 'Melebihi' : 'Waspada'}
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDelete(b.id)}
                    className="rounded-lg p-1.5 text-muted hover:bg-danger/10 hover:text-danger"
                    title="Hapus anggaran"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>

                <div className="mt-3 flex items-baseline justify-between text-sm">
                  <span className="font-extrabold tabular-nums">
                    {formatRupiah(b.spent, privacyMode)}
                  </span>
                  <span className="text-xs text-muted tabular-nums">
                    dari {formatRupiah(b.monthly_limit, privacyMode)} ({b.percent.toFixed(0)}%)
                  </span>
                </div>

                <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-surface-elevated">
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{
                      width: `${Math.min(b.percent, 100)}%`,
                      backgroundColor: barColor,
                    }}
                  />
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
