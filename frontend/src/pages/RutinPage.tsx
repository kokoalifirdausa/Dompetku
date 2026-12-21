import { useCallback, useEffect, useState } from 'react'
import { Pause, Play, Plus, Trash2 } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { Category, TransactionType, Wallet } from '../types'
import { formatRupiah, formatShortDate, todayJakartaISO } from '../utils/format'

interface RecurringItem {
  id: number
  name: string
  type: TransactionType
  amount: number
  wallet_id: number
  wallet_name: string | null
  category_id: number | null
  category_name: string | null
  frequency: 'harian' | 'mingguan' | 'bulanan' | 'tahunan'
  interval_value: number
  next_run_date: string
  is_active: boolean
  note: string
}

interface RutinPageProps {
  wallets: Wallet[]
  categories: Category[]
}

export function RutinPage({ wallets, categories }: RutinPageProps) {
  const { privacyMode } = useApp()
  const [items, setItems] = useState<RecurringItem[]>([])
  const [name, setName] = useState('')
  const [type, setType] = useState<TransactionType>('keluar')
  const [amount, setAmount] = useState('')
  const [walletId, setWalletId] = useState<number>(wallets[0]?.id || 0)
  const [categoryId, setCategoryId] = useState<number | ''>('')
  const [frequency, setFrequency] = useState<'harian' | 'mingguan' | 'bulanan' | 'tahunan'>('bulanan')
  const [nextRunDate, setNextRunDate] = useState(todayJakartaISO())
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!walletId && wallets[0]) setWalletId(wallets[0].id)
  }, [wallets, walletId])

  const loadItems = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiFetch<RecurringItem[]>('/api/recurring')
      setItems(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat transaksi berulang.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadItems()
  }, [loadItems])

  const filteredCats = categories.filter((c) => c.type === type)

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    const val = Number(amount.replace(/\D/g, ''))
    if (!name.trim() || val <= 0 || !walletId) {
      setError('Lengkapi nama, dompet, dan nominal > 0.')
      return
    }
    try {
      await apiFetch('/api/recurring', {
        method: 'POST',
        body: JSON.stringify({
          name: name.trim(),
          type,
          amount: val,
          wallet_id: walletId,
          category_id: type === 'transfer' ? null : categoryId || null,
          frequency,
          interval_value: 1,
          next_run_date: nextRunDate,
          is_active: true,
        }),
      })
      setName('')
      setAmount('')
      loadItems()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan jadwal rutin.')
    }
  }

  const toggleActive = async (item: RecurringItem) => {
    try {
      await apiFetch(`/api/recurring/${item.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !item.is_active }),
      })
      loadItems()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal mengubah status.')
    }
  }

  const handleDelete = async (id: number) => {
    try {
      await apiFetch(`/api/recurring/${id}`, { method: 'DELETE' })
      loadItems()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus jadwal rutin.')
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Rutin & Rencana</h1>
        <p className="mt-0.5 text-sm text-muted">
          Atur tagihan atau pemasukan berulang. Bot Telegram akan mengingatkan saat jatuh tempo.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <form onSubmit={handleAdd} className="card-surface rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-bold">Tambah Jadwal Berulang</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Nama (mis. Listrik PLN)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <select
            value={type}
            onChange={(e) => {
              setType(e.target.value as TransactionType)
              setCategoryId('')
            }}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="keluar">Pengeluaran</option>
            <option value="masuk">Pemasukan</option>
          </select>
          <input
            type="text"
            inputMode="numeric"
            required
            value={amount}
            onChange={(e) => setAmount(e.target.value.replace(/\D/g, ''))}
            placeholder="Nominal (Rp)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm tabular-nums text-text outline-none focus:border-accent"
          />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-5">
          <select
            value={walletId}
            onChange={(e) => setWalletId(Number(e.target.value))}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            {wallets.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value ? Number(e.target.value) : '')}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="">Kategori (opsional)</option>
            {filteredCats.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            value={frequency}
            onChange={(e) => setFrequency(e.target.value as typeof frequency)}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="harian">Harian</option>
            <option value="mingguan">Mingguan</option>
            <option value="bulanan">Bulanan</option>
            <option value="tahunan">Tahunan</option>
          </select>
          <input
            type="date"
            value={nextRunDate}
            onChange={(e) => setNextRunDate(e.target.value)}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <button
            type="submit"
            className="flex items-center justify-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" /> Simpan
          </button>
        </div>
      </form>

      {loading && items.length === 0 ? (
        <div className="card-surface rounded-2xl p-8 text-center text-sm text-muted">
          Memuat transaksi berulang...
        </div>
      ) : items.length === 0 ? (
        <div className="card-surface rounded-2xl p-10 text-center text-sm text-muted">
          Belum ada transaksi berulang.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.id}
              className="card-surface card-surface-interactive flex flex-col gap-3 rounded-2xl p-4 sm:flex-row sm:items-center sm:justify-between"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold">{item.name}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-semibold capitalize ${
                      item.is_active ? 'bg-income/15 text-income' : 'bg-surface-elevated text-muted'
                    }`}
                  >
                    {item.is_active ? 'Aktif' : 'Dijeda'}
                  </span>
                </div>
                <div className="mt-0.5 text-xs text-muted capitalize">
                  {item.frequency} · {item.wallet_name || '-'} · Jatuh tempo:{' '}
                  {formatShortDate(item.next_run_date)}
                </div>
              </div>
              <div className="flex items-center justify-between gap-3 sm:justify-end">
                <span
                  className={`text-base font-extrabold tabular-nums ${
                    item.type === 'masuk' ? 'text-income' : 'text-expense'
                  }`}
                >
                  {formatRupiah(item.amount, privacyMode)}
                </span>
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => toggleActive(item)}
                    className="rounded-lg p-1.5 text-muted hover:bg-surface-elevated hover:text-text"
                    title={item.is_active ? 'Jeda' : 'Aktifkan'}
                  >
                    {item.is_active ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    className="rounded-lg p-1.5 text-muted hover:bg-danger/10 hover:text-danger"
                    title="Hapus"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
