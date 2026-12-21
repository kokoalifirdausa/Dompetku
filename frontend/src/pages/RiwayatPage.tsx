import { useCallback, useEffect, useState } from 'react'
import {
  ArrowLeftRight,
  ChevronLeft,
  ChevronRight,
  Download,
  Pencil,
  RotateCcw,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { Category, Transaction, TransactionListResponse, Wallet } from '../types'
import { formatRupiah, formatShortDate } from '../utils/format'

interface RiwayatPageProps {
  wallets: Wallet[]
  categories: Category[]
  refreshKey: number
  onEdit: (tx: Transaction) => void
  onChanged: () => void
}

const PAGE_SIZE = 20

export function RiwayatPage({
  wallets,
  categories,
  refreshKey,
  onEdit,
  onChanged,
}: RiwayatPageProps) {
  const { privacyMode } = useApp()

  const [q, setQ] = useState('')
  const [txType, setTxType] = useState('')
  const [walletId, setWalletId] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [minAmount, setMinAmount] = useState('')
  const [maxAmount, setMaxAmount] = useState('')
  const [offset, setOffset] = useState(0)

  const [data, setData] = useState<TransactionListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [deletedTx, setDeletedTx] = useState<Transaction | null>(null)

  const buildParams = useCallback(
    (includePaging = true) => {
      const p = new URLSearchParams()
      if (q.trim()) p.set('q', q.trim())
      if (txType) p.set('type', txType)
      if (walletId) p.set('wallet_id', walletId)
      if (categoryId) p.set('category_id', categoryId)
      if (startDate) p.set('start_date', startDate)
      if (endDate) p.set('end_date', endDate)
      if (minAmount.replace(/\D/g, '')) p.set('min_amount', minAmount.replace(/\D/g, ''))
      if (maxAmount.replace(/\D/g, '')) p.set('max_amount', maxAmount.replace(/\D/g, ''))
      if (includePaging) {
        p.set('limit', String(PAGE_SIZE))
        p.set('offset', String(offset))
      }
      return p
    },
    [q, txType, walletId, categoryId, startDate, endDate, minAmount, maxAmount, offset],
  )

  const loadList = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await apiFetch<TransactionListResponse>(
        `/api/transactions?${buildParams(true)}`,
      )
      setData(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat riwayat transaksi.')
    } finally {
      setLoading(false)
    }
  }, [buildParams])

  useEffect(() => {
    loadList()
  }, [loadList, refreshKey])

  const resetFilters = () => {
    setQ('')
    setTxType('')
    setWalletId('')
    setCategoryId('')
    setStartDate('')
    setEndDate('')
    setMinAmount('')
    setMaxAmount('')
    setOffset(0)
  }

  const handleDelete = async (tx: Transaction) => {
    try {
      await apiFetch(`/api/transactions/${tx.id}`, { method: 'DELETE' })
      setDeletedTx(tx)
      onChanged()
      loadList()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus transaksi.')
    }
  }

  const handleUndo = async () => {
    if (!deletedTx) return
    try {
      await apiFetch(`/api/transactions/${deletedTx.id}/restore`, { method: 'POST' })
      setDeletedTx(null)
      onChanged()
      loadList()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memulihkan transaksi.')
    }
  }

  const handleExport = (fmt: 'csv' | 'xlsx' | 'pdf') => {
    const url = `/api/transactions/export/${fmt}?${buildParams(false)}`
    window.open(url, '_blank', 'noopener,noreferrer')
  }

  const total = data?.total ?? 0
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Riwayat Transaksi</h1>
          <p className="mt-0.5 text-sm text-muted">
            Cari, saring, ubah, hapus (bisa di-undo), dan ekspor data transaksimu.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(['csv', 'xlsx', 'pdf'] as const).map((fmt) => (
            <button
              key={fmt}
              type="button"
              onClick={() => handleExport(fmt)}
              className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3.5 py-2 text-xs font-semibold text-text hover:bg-surface-elevated"
            >
              <Download className="h-3.5 w-3.5 text-accent" />
              {fmt === 'xlsx' ? 'Excel' : fmt.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      {/* Undo Banner */}
      {deletedTx && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-accent/40 bg-accent/10 px-4 py-3 text-sm">
          <span>
            Transaksi <strong>{deletedTx.note || deletedTx.category_name || deletedTx.type}</strong> (
            {formatRupiah(deletedTx.amount, privacyMode)}) dihapus.
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleUndo}
              className="inline-flex items-center gap-1.5 rounded-full bg-accent px-3.5 py-1 text-xs font-bold text-accent-text hover:bg-accent-hover"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Undo
            </button>
            <button
              type="button"
              onClick={() => setDeletedTx(null)}
              className="rounded-full p-1 text-muted hover:text-text"
              aria-label="Tutup"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Filter Bar */}
      <div className="card-surface rounded-2xl p-4 space-y-3">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="text"
              value={q}
              onChange={(e) => {
                setQ(e.target.value)
                setOffset(0)
              }}
              placeholder="Cari catatan, kategori, atau dompet..."
              className="w-full rounded-xl border border-border bg-bg py-2 pl-9 pr-3 text-sm text-text outline-none focus:border-accent"
            />
          </div>

          <select
            value={txType}
            onChange={(e) => {
              setTxType(e.target.value)
              setOffset(0)
            }}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="">Semua jenis</option>
            <option value="keluar">Pengeluaran</option>
            <option value="masuk">Pemasukan</option>
            <option value="transfer">Transfer</option>
          </select>

          <select
            value={walletId}
            onChange={(e) => {
              setWalletId(e.target.value)
              setOffset(0)
            }}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="">Semua dompet</option>
            {wallets.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <select
            value={categoryId}
            onChange={(e) => {
              setCategoryId(e.target.value)
              setOffset(0)
            }}
            className="col-span-2 rounded-xl border border-border bg-bg px-3 py-2 text-xs text-text outline-none focus:border-accent md:col-span-1"
          >
            <option value="">Semua kategori</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.type})
              </option>
            ))}
          </select>

          <input
            type="date"
            value={startDate}
            onChange={(e) => {
              setStartDate(e.target.value)
              setOffset(0)
            }}
            title="Tanggal mulai"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-xs text-text outline-none focus:border-accent"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => {
              setEndDate(e.target.value)
              setOffset(0)
            }}
            title="Tanggal akhir"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-xs text-text outline-none focus:border-accent"
          />
          <input
            type="text"
            inputMode="numeric"
            value={minAmount}
            onChange={(e) => {
              setMinAmount(e.target.value.replace(/\D/g, ''))
              setOffset(0)
            }}
            placeholder="Nominal min"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-xs tabular-nums text-text outline-none focus:border-accent"
          />
          <div className="flex gap-2">
            <input
              type="text"
              inputMode="numeric"
              value={maxAmount}
              onChange={(e) => {
                setMaxAmount(e.target.value.replace(/\D/g, ''))
                setOffset(0)
              }}
              placeholder="Nominal maks"
              className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-xs tabular-nums text-text outline-none focus:border-accent"
            />
            <button
              type="button"
              onClick={resetFilters}
              className="shrink-0 rounded-xl border border-border px-2.5 text-xs font-medium text-muted hover:text-text"
              title="Reset filter"
            >
              Reset
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      {/* Desktop Table */}
      <div className="card-surface hidden overflow-hidden rounded-2xl md:block">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-surface-elevated/60 text-left text-xs text-muted">
              <th className="px-4 py-3 font-semibold">Tanggal</th>
              <th className="px-4 py-3 font-semibold">Catatan</th>
              <th className="px-4 py-3 font-semibold">Kategori</th>
              <th className="px-4 py-3 font-semibold">Dompet</th>
              <th className="px-4 py-3 text-right font-semibold">Nominal</th>
              <th className="px-4 py-3 text-right font-semibold">Aksi</th>
            </tr>
          </thead>
          <tbody>
            {loading && !data ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-muted">
                  Memuat transaksi...
                </td>
              </tr>
            ) : data && data.items.length > 0 ? (
              data.items.map((tx) => {
                const isTransfer = tx.type === 'transfer'
                return (
                  <tr
                    key={tx.id}
                    className="border-b border-border/60 last:border-0 hover:bg-surface-elevated/50"
                  >
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-muted">
                      {formatShortDate(tx.date)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold">
                        {tx.note || tx.category_name || (isTransfer ? 'Transfer' : '-')}
                      </div>
                      <div className="text-[11px] capitalize text-muted">Sumber: {tx.source}</div>
                    </td>
                    <td className="px-4 py-3">
                      {isTransfer ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-surface-elevated px-2.5 py-0.5 text-xs font-medium text-muted">
                          <ArrowLeftRight className="h-3 w-3" /> Transfer
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 text-xs font-medium">
                          <span
                            className="h-2.5 w-2.5 rounded-full"
                            style={{ backgroundColor: tx.category_color || '#64748b' }}
                          />
                          {tx.category_name || 'Tanpa kategori'}
                        </span>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-muted">
                      {isTransfer
                        ? `${tx.wallet_name} → ${tx.to_wallet_name}`
                        : tx.wallet_name || '-'}
                    </td>
                    <td
                      className={`whitespace-nowrap px-4 py-3 text-right font-bold tabular-nums ${
                        isTransfer
                          ? 'text-muted'
                          : tx.type === 'masuk'
                            ? 'text-income'
                            : 'text-expense'
                      }`}
                    >
                      {isTransfer ? '' : tx.type === 'masuk' ? '+ ' : '- '}
                      {formatRupiah(tx.amount, privacyMode)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => onEdit(tx)}
                          className="rounded-lg p-1.5 text-muted hover:bg-surface-elevated hover:text-text"
                          title="Ubah"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(tx)}
                          className="rounded-lg p-1.5 text-muted hover:bg-danger/10 hover:text-danger"
                          title="Hapus"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })
            ) : (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-muted">
                  Tidak ada transaksi yang cocok dengan filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Mobile Cards */}
      <div className="space-y-2.5 md:hidden">
        {loading && !data ? (
          <div className="rounded-2xl border border-border bg-surface p-6 text-center text-sm text-muted">
            Memuat transaksi...
          </div>
        ) : data && data.items.length > 0 ? (
          data.items.map((tx) => {
            const isTransfer = tx.type === 'transfer'
            return (
              <div key={tx.id} className="card-surface card-surface-interactive rounded-2xl p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="truncate text-sm font-bold">
                      {tx.note || tx.category_name || (isTransfer ? 'Transfer' : '-')}
                    </div>
                    <div className="mt-0.5 text-xs text-muted">
                      {formatShortDate(tx.date)} ·{' '}
                      {isTransfer
                        ? `${tx.wallet_name} → ${tx.to_wallet_name}`
                        : `${tx.category_name || 'Tanpa kategori'} · ${tx.wallet_name || '-'}`}
                    </div>
                  </div>
                  <div
                    className={`shrink-0 text-sm font-extrabold tabular-nums ${
                      isTransfer
                        ? 'text-muted'
                        : tx.type === 'masuk'
                          ? 'text-income'
                          : 'text-expense'
                    }`}
                  >
                    {isTransfer ? '' : tx.type === 'masuk' ? '+ ' : '- '}
                    {formatRupiah(tx.amount, privacyMode)}
                  </div>
                </div>
                <div className="mt-3 flex justify-end gap-2 border-t border-border/60 pt-2">
                  <button
                    type="button"
                    onClick={() => onEdit(tx)}
                    className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-1 text-xs font-medium text-muted hover:text-text"
                  >
                    <Pencil className="h-3.5 w-3.5" /> Ubah
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(tx)}
                    className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-1 text-xs font-medium text-danger hover:bg-danger/10"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Hapus
                  </button>
                </div>
              </div>
            )
          })
        ) : (
          <div className="rounded-2xl border border-border bg-surface p-6 text-center text-sm text-muted">
            Tidak ada transaksi yang cocok dengan filter.
          </div>
        )}
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-muted">
        <span>
          Menampilkan {data?.items.length ?? 0} dari {total} transaksi
        </span>
        <div className="inline-flex items-center gap-2">
          <button
            type="button"
            disabled={offset === 0}
            onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-3 py-1.5 font-semibold text-text disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" /> Sebelumnya
          </button>
          <span className="font-semibold text-text">
            {currentPage} / {totalPages}
          </span>
          <button
            type="button"
            disabled={offset + PAGE_SIZE >= total}
            onClick={() => setOffset((o) => o + PAGE_SIZE)}
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-3 py-1.5 font-semibold text-text disabled:opacity-40"
          >
            Berikutnya <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  )
}
