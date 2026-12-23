import { useMemo, useState } from 'react'
import { Archive, ArchiveRestore, Pencil, Plus, Search, X } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { Wallet, WalletType } from '../types'
import { formatRupiah } from '../utils/format'
import {
  findProviderForWalletName,
  PROVIDER_PRESETS,
  QUICK_ADD_IDS,
  type ProviderGroup,
  type ProviderPreset,
} from '../utils/providers'

interface DompetPageProps {
  wallets: Wallet[]
  onChanged: () => void
}

const GROUP_TABS: { key: ProviderGroup; label: string }[] = [
  { key: 'bank', label: 'Bank' },
  { key: 'e-wallet', label: 'E-wallet' },
  { key: 'e-money', label: 'E-money' },
  { key: 'tunai', label: 'Tunai' },
]

function ProviderBadge({
  label,
  color,
  textColor = '#ffffff',
  size = 'md',
}: {
  label: string
  color: string
  textColor?: string
  size?: 'sm' | 'md' | 'lg'
}) {
  const cls =
    size === 'sm'
      ? 'h-7 w-7 rounded-lg text-[9px]'
      : size === 'lg'
        ? 'h-12 w-12 rounded-2xl text-[11px]'
        : 'h-10 w-10 rounded-xl text-[10px]'
  return (
    <div
      className={`flex shrink-0 items-center justify-center font-extrabold tracking-tight shadow-sm ${cls}`}
      style={{ backgroundColor: color, color: textColor }}
      aria-hidden="true"
    >
      {label}
    </div>
  )
}

export function DompetPage({ wallets, onChanged }: DompetPageProps) {
  const { privacyMode } = useApp()
  const [modalOpen, setModalOpen] = useState(false)
  const [editingWallet, setEditingWallet] = useState<Wallet | null>(null)
  const [activeGroup, setActiveGroup] = useState<ProviderGroup>('bank')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedPreset, setSelectedPreset] = useState<ProviderPreset | null>(null)
  const [name, setName] = useState('')
  const [type, setType] = useState<WalletType>('bank')
  const [color, setColor] = useState('#005baa')
  const [initialBalance, setInitialBalance] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const totalBalance = wallets.reduce((acc, w) => acc + w.balance, 0)
  const maxBalance = Math.max(1, ...wallets.map((w) => Math.max(0, w.balance)))

  const quickAddPresets = useMemo(() => {
    const existingNames = new Set(wallets.map((w) => w.name.toLowerCase()))
    return QUICK_ADD_IDS.map((id) => PROVIDER_PRESETS.find((p) => p.id === id))
      .filter((p): p is ProviderPreset => Boolean(p))
      .filter((p) => !existingNames.has(p.name.toLowerCase()))
  }, [wallets])

  const filteredPresets = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return PROVIDER_PRESETS.filter((p) => {
      if (q) return p.name.toLowerCase().includes(q) || p.shortLabel.toLowerCase().includes(q)
      return p.group === activeGroup
    })
  }, [activeGroup, searchQuery])

  const openNewModal = (preset?: ProviderPreset) => {
    setEditingWallet(null)
    setError(null)
    setSearchQuery('')
    if (preset) {
      setActiveGroup(preset.group)
      setSelectedPreset(preset)
      setName(preset.name)
      setType(preset.walletType)
      setColor(preset.color)
    } else {
      setActiveGroup('bank')
      setSelectedPreset(null)
      setName('')
      setType('bank')
      setColor('#005baa')
    }
    setInitialBalance('')
    setModalOpen(true)
  }

  const openEditModal = (w: Wallet) => {
    setEditingWallet(w)
    setError(null)
    setSearchQuery('')
    setSelectedPreset(findProviderForWalletName(w.name) || null)
    setName(w.name)
    setType(w.type)
    setColor(w.color || '#6366f1')
    setInitialBalance(String(w.initial_balance))
    setModalOpen(true)
  }

  const pickPreset = (preset: ProviderPreset) => {
    setSelectedPreset(preset)
    setName(preset.name)
    setType(preset.walletType)
    setColor(preset.color)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) {
      setError('Nama rekening atau dompet wajib diisi.')
      return
    }
    setError(null)
    setSaving(true)
    const parsedBal = initialBalance ? Number(initialBalance.replace(/[^\d-]/g, '')) : 0
    try {
      if (editingWallet) {
        await apiFetch(`/api/wallets/${editingWallet.id}`, {
          method: 'PATCH',
          body: JSON.stringify({
            name: name.trim(),
            type,
            color,
            initial_balance: parsedBal,
          }),
        })
      } else {
        await apiFetch('/api/wallets', {
          method: 'POST',
          body: JSON.stringify({
            name: name.trim(),
            type,
            color,
            icon: selectedPreset?.id || 'wallet',
            initial_balance: parsedBal,
          }),
        })
      }
      setModalOpen(false)
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan rekening/dompet.')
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
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Rekening saya</h1>
          <p className="mt-0.5 text-sm text-muted">
            Total saldo semua dompet:{' '}
            <strong className="text-text tabular-nums">{formatRupiah(totalBalance, privacyMode)}</strong>
          </p>
        </div>
        <button
          type="button"
          onClick={() => openNewModal()}
          className="inline-flex items-center gap-1.5 rounded-full bg-accent px-4 py-2 text-sm font-bold text-accent-text shadow-sm transition hover:bg-accent-hover"
        >
          <Plus className="h-4 w-4 stroke-[2.5]" />
          Baru
        </button>
      </div>

      {error && !modalOpen && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      {/* Daftar Rekening dengan Bar Proporsional */}
      <div className="card-surface rounded-2xl p-5 space-y-4">
        {wallets.length === 0 ? (
          <div className="py-10 text-center text-sm text-muted">
            Belum ada rekening atau dompet. Klik tombol <strong>+ Baru</strong> untuk menambahkan.
          </div>
        ) : (
          wallets.map((w) => {
            const preset = findProviderForWalletName(w.name)
            const badgeColor = preset?.color || w.color || '#6366f1'
            const badgeLabel = preset?.shortLabel || w.name.slice(0, 3).toUpperCase()
            const ratio = Math.max(4, Math.min(100, (Math.max(0, w.balance) / maxBalance) * 100))

            return (
              <div
                key={w.id}
                className="group flex items-center gap-3.5 rounded-xl p-2 transition hover:bg-surface-elevated/60"
              >
                <ProviderBadge
                  label={badgeLabel}
                  color={badgeColor}
                  textColor={preset?.textColor}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <div className="min-w-0">
                      <span className="truncate text-sm font-bold">{w.name}</span>
                      <span className="ml-2 text-[11px] capitalize text-muted">{w.type}</span>
                    </div>
                    <span className="shrink-0 text-sm font-extrabold tabular-nums">
                      {formatRupiah(w.balance, privacyMode)}
                    </span>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-surface-elevated">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${ratio}%`, backgroundColor: badgeColor }}
                    />
                  </div>
                </div>
                <div className="flex shrink-0 gap-1 opacity-80 transition group-hover:opacity-100">
                  <button
                    type="button"
                    onClick={() => openEditModal(w)}
                    className="rounded-lg p-1.5 text-muted hover:bg-surface hover:text-text"
                    title="Ubah rekening"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleArchive(w)}
                    className="rounded-lg p-1.5 text-muted hover:bg-surface hover:text-danger"
                    title={w.is_archived ? 'Pulihkan' : 'Arsipkan'}
                  >
                    {w.is_archived ? (
                      <ArchiveRestore className="h-4 w-4" />
                    ) : (
                      <Archive className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>
            )
          })
        )}
      </div>

      {/* Tambah Cepat Bank & E-Wallet */}
      {quickAddPresets.length > 0 && (
        <div className="card-surface rounded-2xl p-4">
          <div className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-muted">
            Tambah cepat
          </div>
          <div className="flex gap-2 overflow-x-auto pb-1">
            {quickAddPresets.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => openNewModal(p)}
                className="flex shrink-0 items-center gap-2 rounded-full border border-border bg-surface-elevated/60 py-1.5 pl-1.5 pr-3.5 text-xs font-semibold transition hover:border-accent hover:bg-surface-elevated"
              >
                <ProviderBadge
                  label={p.shortLabel}
                  color={p.color}
                  textColor={p.textColor}
                  size="sm"
                />
                <span>{p.name}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Modal Rekening Baru / Ubah */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/65 p-0 backdrop-blur-sm sm:items-center sm:p-4">
          <div className="card-surface max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-3xl p-6 shadow-2xl sm:rounded-3xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-extrabold">
                {editingWallet ? 'Ubah rekening' : 'Rekening baru'}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg p-1.5 text-muted hover:bg-surface-elevated hover:text-text"
                aria-label="Tutup dialog"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {!editingWallet && (
              <div className="mb-4 space-y-3">
                <p className="text-xs font-medium text-muted">Pilih bank atau dompet</p>
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Cari bank atau dompet..."
                    className="w-full rounded-xl border border-border bg-bg py-2 pl-9 pr-3 text-sm text-text outline-none focus:border-accent"
                  />
                </div>

                {!searchQuery.trim() && (
                  <div className="flex gap-1.5 overflow-x-auto pb-0.5">
                    {GROUP_TABS.map((tab) => (
                      <button
                        key={tab.key}
                        type="button"
                        onClick={() => setActiveGroup(tab.key)}
                        className={`shrink-0 rounded-full px-3.5 py-1 text-xs font-semibold transition ${
                          activeGroup === tab.key
                            ? 'bg-accent text-accent-text'
                            : 'border border-border bg-surface-elevated text-muted hover:text-text'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>
                )}

                <div className="grid max-h-56 grid-cols-3 gap-2.5 overflow-y-auto pr-1 sm:grid-cols-4">
                  {filteredPresets.map((preset) => {
                    const active = selectedPreset?.id === preset.id
                    return (
                      <button
                        key={preset.id}
                        type="button"
                        onClick={() => pickPreset(preset)}
                        className={`flex flex-col items-center gap-1.5 rounded-2xl border p-2.5 text-center transition ${
                          active
                            ? 'border-accent bg-accent/15 ring-1 ring-accent'
                            : 'border-border bg-surface-elevated/40 hover:border-border-strong hover:bg-surface-elevated'
                        }`}
                      >
                        <ProviderBadge
                          label={preset.shortLabel}
                          color={preset.color}
                          textColor={preset.textColor}
                          size="lg"
                        />
                        <span className="line-clamp-1 text-[11px] font-semibold">
                          {preset.name}
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            {error && (
              <div className="mb-3 rounded-xl border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-danger">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3 border-t border-border pt-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-muted">
                  Nama rekening atau dompet
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Contoh: BCA Utama, GoPay, Flazz BCA"
                  className="w-full rounded-xl border border-border bg-bg px-3.5 py-2 text-sm text-text outline-none focus:border-accent"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-muted">Jenis</label>
                  <select
                    value={type}
                    onChange={(e) => setType(e.target.value as WalletType)}
                    className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
                  >
                    <option value="bank">Bank</option>
                    <option value="e-wallet">E-wallet / E-money</option>
                    <option value="tunai">Tunai</option>
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-muted">
                    Saldo awal (Rp)
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={initialBalance}
                    onChange={(e) => setInitialBalance(e.target.value.replace(/[^\d-]/g, ''))}
                    placeholder="0"
                    className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm tabular-nums text-text outline-none focus:border-accent"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-xl border border-border px-4 py-2 text-sm font-medium text-muted hover:text-text"
                >
                  Batal
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-xl bg-accent px-5 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover disabled:opacity-60"
                >
                  {saving ? 'Menyimpan...' : editingWallet ? 'Simpan Perubahan' : 'Simpan Rekening'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
