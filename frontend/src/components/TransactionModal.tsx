import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { apiFetch } from '../api/client'
import type { Category, Transaction, TransactionType, Wallet } from '../types'
import { todayJakartaISO } from '../utils/format'

interface TransactionModalProps {
  open: boolean
  initialType?: TransactionType
  editingTx?: Transaction | null
  wallets: Wallet[]
  categories: Category[]
  onClose: () => void
  onSaved: () => void
}

function formatInputDigits(value: number | string): string {
  const digits = String(value).replace(/\D/g, '')
  return digits ? digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.') : ''
}

export function TransactionModal({
  open,
  initialType = 'keluar',
  editingTx = null,
  wallets,
  categories,
  onClose,
  onSaved,
}: TransactionModalProps) {
  const isEdit = Boolean(editingTx)
  const [type, setType] = useState<TransactionType>(initialType)
  const [date, setDate] = useState(todayJakartaISO())
  const [amount, setAmount] = useState('')
  const [adminFee, setAdminFee] = useState('')
  const [walletId, setWalletId] = useState<number>(wallets[0]?.id || 0)
  const [toWalletId, setToWalletId] = useState<number>(wallets[1]?.id || 0)
  const [categoryId, setCategoryId] = useState<number | ''>('')
  const [note, setNote] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setError(null)
    if (editingTx) {
      setType(editingTx.type)
      setDate(editingTx.date)
      setAmount(formatInputDigits(editingTx.amount))
      setAdminFee('')
      setWalletId(editingTx.wallet_id)
      setToWalletId(editingTx.to_wallet_id || wallets.find((w) => w.id !== editingTx.wallet_id)?.id || editingTx.wallet_id)
      setCategoryId(editingTx.category_id ?? '')
      setNote(editingTx.note || '')
      return
    }
    setType(initialType)
    setDate(todayJakartaISO())
    setAmount('')
    setAdminFee('')
    setNote('')
    const first = wallets[0]?.id || 0
    const second = wallets.find((w) => w.id !== first)?.id || first
    setWalletId(first)
    setToWalletId(second)
    setCategoryId('')
  }, [open, initialType, editingTx, wallets])

  useEffect(() => {
    if (!open || type === 'transfer') return
    const filtered = categories.filter((c) => c.type === type)
    if (categoryId !== '' && !filtered.some((c) => c.id === categoryId)) {
      setCategoryId(filtered[0]?.id || '')
    } else if (categoryId === '' && !isEdit) {
      setCategoryId(filtered[0]?.id || '')
    }
  }, [open, type, categories, categoryId, isEdit])

  if (!open) return null

  const filteredCategories = categories.filter((c) => c.type === type)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    const parsedAmount = Number(amount.replace(/\D/g, ''))
    if (!Number.isInteger(parsedAmount) || parsedAmount <= 0) {
      setError('Nominal harus berupa angka rupiah lebih dari 0.')
      return
    }
    if (!walletId) {
      setError('Pilih dompet terlebih dahulu.')
      return
    }
    const parsedFee = adminFee ? Number(adminFee.replace(/\D/g, '')) : 0

    const payload: Record<string, unknown> = {
      date,
      type,
      amount: parsedAmount,
      wallet_id: walletId,
      note: note.trim(),
    }
    if (type === 'transfer') {
      if (!toWalletId || toWalletId === walletId) {
        setError('Pilih dompet tujuan yang berbeda dari dompet asal.')
        return
      }
      payload.to_wallet_id = toWalletId
      payload.category_id = null
      if (!isEdit) payload.admin_fee = parsedFee
    } else {
      payload.to_wallet_id = null
      payload.category_id = categoryId || null
    }
    if (!isEdit) payload.source = 'web'

    setSubmitting(true)
    try {
      if (isEdit && editingTx) {
        await apiFetch(`/api/transactions/${editingTx.id}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        })
      } else {
        await apiFetch('/api/transactions', {
          method: 'POST',
          body: JSON.stringify(payload),
        })
      }
      onSaved()
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan transaksi.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/65 p-0 backdrop-blur-sm sm:items-center sm:p-4">
      <div className="card-surface w-full max-w-md rounded-t-3xl p-6 shadow-2xl sm:rounded-3xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold">
            {isEdit
              ? 'Ubah Transaksi'
              : type === 'transfer'
                ? 'Transfer Antar Dompet'
                : type === 'masuk'
                  ? 'Catat Pemasukan'
                  : 'Catat Pengeluaran'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-muted hover:bg-surface-elevated hover:text-text"
            aria-label="Tutup dialog"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mb-4 grid grid-cols-3 gap-1 rounded-xl bg-surface-elevated p-1">
          {(['keluar', 'masuk', 'transfer'] as TransactionType[]).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setType(t)}
              className={`rounded-lg py-1.5 text-sm font-semibold transition ${
                type === t
                  ? 'bg-accent text-accent-text shadow'
                  : 'text-muted hover:text-text'
              }`}
            >
              {t === 'keluar' ? 'Pengeluaran' : t === 'masuk' ? 'Pemasukan' : 'Transfer'}
            </button>
          ))}
        </div>

        {error && (
          <div className="mb-3 rounded-xl border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Nominal (Rp)</label>
            <input
              type="text"
              inputMode="numeric"
              required
              autoFocus
              value={amount}
              onChange={(e) => setAmount(formatInputDigits(e.target.value))}
              placeholder="Contoh: 25.000"
              className="w-full rounded-xl border border-border bg-bg px-3.5 py-2.5 text-lg font-bold tabular-nums text-text outline-none focus:border-accent"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">
                {type === 'transfer' ? 'Dari dompet' : 'Dompet'}
              </label>
              <select
                value={walletId}
                onChange={(e) => setWalletId(Number(e.target.value))}
                className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
              >
                {wallets.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </div>

            {type === 'transfer' ? (
              <div>
                <label className="mb-1 block text-xs font-medium text-muted">Ke dompet</label>
                <select
                  value={toWalletId}
                  onChange={(e) => setToWalletId(Number(e.target.value))}
                  className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
                >
                  {wallets.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div>
                <label className="mb-1 block text-xs font-medium text-muted">Kategori</label>
                <select
                  value={categoryId}
                  onChange={(e) => setCategoryId(e.target.value ? Number(e.target.value) : '')}
                  className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
                >
                  {filteredCategories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Tanggal</label>
              <input
                type="date"
                required
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
              />
            </div>

            {type === 'transfer' && !isEdit && (
              <div>
                <label className="mb-1 block text-xs font-medium text-muted">Biaya admin (Rp)</label>
                <input
                  type="text"
                  inputMode="numeric"
                  value={adminFee}
                  onChange={(e) => setAdminFee(formatInputDigits(e.target.value))}
                  placeholder="0"
                  className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm tabular-nums text-text outline-none focus:border-accent"
                />
              </div>
            )}
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Catatan</label>
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder={type === 'transfer' ? 'Contoh: Top up GoPay' : 'Contoh: Nasi padang siang'}
              className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-border px-4 py-2 text-sm font-medium text-muted hover:text-text"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-accent px-5 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover disabled:opacity-60"
            >
              {submitting ? 'Menyimpan...' : isEdit ? 'Simpan Perubahan' : 'Simpan'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
