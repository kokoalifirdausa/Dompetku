import { useState } from 'react'
import { Archive, ArchiveRestore, Pencil, Plus, Wallet as WalletIcon } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { Wallet, WalletType } from '../types'
import { formatRupiah } from '../utils/format'

interface DompetPageProps {
  wallets: Wallet[]
  onChanged: () => void
}

export function DompetPage({ wallets, onChanged }: DompetPageProps) {
  const { privacyMode } = useApp()
  const [name, setName] = useState('')
  const [type, setType] = useState<WalletType>('bank')
  const [initialBalance, setInitialBalance] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const totalBalance = wallets.reduce((acc, w) => acc + w.balance, 0)

  const startEdit = (w: Wallet) => {
    setEditingId(w.id)
    setName(w.name)
    setType(w.type)
    setInitialBalance(String(w.initial_balance))
    setError(null)
  }

  const resetForm = () => {
    setEditingId(null)
    setName('')
    setType('bank')
    setInitialBalance('')
    setError(null)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) return
    setError(null)
    setSaving(true)
    const parsedBal = initialBalance ? Number(initialBalance.replace(/[^\d-]/g, '')) : 0
    try {
      if (editingId !== null) {
        await apiFetch(`/api/wallets/${editingId}`, {
          method: 'PATCH',
          body: JSON.stringify({ name: name.trim(), type, initial_balance: parsedBal }),
        })
      } else {
        await apiFetch('/api/wallets', {
          method: 'POST',
          body: JSON.stringify({ name: name.trim(), type, initial_balance: parsedBal }),
        })
      }
      resetForm()
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan dompet.')
    } finally {
      setSaving(false)
    }
  }

  const toggleArchive = async (w: Wallet) => {
    try {
      await apiFetch(`/api/wallets/${w.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_archived: !w.is_archived }),
      })
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memperbarui status dompet.')
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Dompet</h1>
        <p className="mt-0.5 text-sm text-muted">
          Total saldo aktif semua dompet:{' '}
          <strong className="text-text tabular-nums">{formatRupiah(totalBalance, privacyMode)}</strong>
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="card-surface rounded-2xl p-5">
        <h2 className="mb-3 text-sm font-bold">
          {editingId !== null ? 'Ubah Dompet' : 'Tambah Dompet Baru'}
        </h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Nama (mis. BCA, GoPay)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <select
            value={type}
            onChange={(e) => setType(e.target.value as WalletType)}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="tunai">Tunai</option>
            <option value="bank">Bank</option>
            <option value="e-wallet">E-Wallet</option>
          </select>
          <input
            type="text"
            inputMode="numeric"
            value={initialBalance}
            onChange={(e) => setInitialBalance(e.target.value.replace(/[^\d-]/g, ''))}
            placeholder="Saldo awal (Rp)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm tabular-nums text-text outline-none focus:border-accent"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={saving}
              className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover disabled:opacity-60"
            >
              <Plus className="h-4 w-4" />
              {editingId !== null ? 'Simpan' : 'Tambah'}
            </button>
            {editingId !== null && (
              <button
                type="button"
                onClick={resetForm}
                className="rounded-xl border border-border px-3 text-xs font-medium text-muted hover:text-text"
              >
                Batal
              </button>
            )}
          </div>
        </div>
      </form>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {wallets.length === 0 ? (
          <div className="card-surface col-span-full rounded-2xl p-10 text-center text-sm text-muted">
            Belum ada dompet. Tambahkan dompet pertamamu di atas.
          </div>
        ) : (
          wallets.map((w) => (
            <div key={w.id} className="card-surface card-surface-interactive rounded-2xl p-5">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div
                    className="flex h-10 w-10 items-center justify-center rounded-xl text-white"
                    style={{ backgroundColor: w.color || '#6366f1' }}
                  >
                    <WalletIcon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <div className="font-bold">{w.name}</div>
                    <div className="text-xs capitalize text-muted">{w.type}</div>
                  </div>
                </div>
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => startEdit(w)}
                    className="rounded-lg p-1.5 text-muted hover:bg-surface-elevated hover:text-text"
                    title="Ubah dompet"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleArchive(w)}
                    className="rounded-lg p-1.5 text-muted hover:bg-surface-elevated hover:text-danger"
                    title={w.is_archived ? 'Pulihkan dompet' : 'Arsipkan dompet'}
                  >
                    {w.is_archived ? (
                      <ArchiveRestore className="h-4 w-4" />
                    ) : (
                      <Archive className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>
              <div className="mt-4 text-2xl font-extrabold tabular-nums">
                {formatRupiah(w.balance, privacyMode)}
              </div>
              <div className="mt-1 text-xs text-muted tabular-nums">
                Saldo awal: {formatRupiah(w.initial_balance, privacyMode)}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
