import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeftRight,
  CheckCircle2,
  FileUp,
  RotateCcw,
  SlidersHorizontal,
} from 'lucide-react'
import { apiFetch } from '../api/client'
import type { Category, TransactionType, Wallet } from '../types'
import { formatRupiah, formatShortDate } from '../utils/format'

interface ImportPreviewRow {
  row_index: number
  date: string
  description: string
  amount: number
  type: TransactionType
  category_id: number | null
  category_name: string | null
  is_duplicate: boolean
  duplicate_reason: string | null
  import_hash: string
  suggested_transfer_wallet_id: number | null
  suggested_transfer_wallet_name: string | null
  selected: boolean
  to_wallet_id: number | null
}

interface ImportBatch {
  id: number
  filename: string
  bank_format: string
  total_rows: number
  imported_rows: number
  skipped_rows: number
  status: 'completed' | 'reverted'
  created_at: string
}

interface ImporPageProps {
  wallets: Wallet[]
  categories: Category[]
  onChanged: () => void
}

export function ImporPage({ wallets, categories, onChanged }: ImporPageProps) {
  const [file, setFile] = useState<File | null>(null)
  const [walletId, setWalletId] = useState<number>(wallets[0]?.id || 0)
  const [bankFormat, setBankFormat] = useState('auto')
  const [detectedFormat, setDetectedFormat] = useState<string | null>(null)
  const [headers, setHeaders] = useState<string[]>([])
  const [rows, setRows] = useState<ImportPreviewRow[]>([])
  const [batches, setBatches] = useState<ImportBatch[]>([])
  const [showMapper, setShowMapper] = useState(false)
  const [dateCol, setDateCol] = useState(0)
  const [descCol, setDescCol] = useState(1)
  const [amountCol, setAmountCol] = useState(2)
  const [typeCol, setTypeCol] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [committing, setCommitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  useEffect(() => {
    if (!walletId && wallets[0]) setWalletId(wallets[0].id)
  }, [wallets, walletId])

  const loadBatches = useCallback(async () => {
    try {
      const res = await apiFetch<ImportBatch[]>('/api/import-batches')
      setBatches(res)
    } catch {
      // abaikan jika kosong
    }
  }, [])

  useEffect(() => {
    loadBatches()
  }, [loadBatches])

  const runPreview = async (customMapping?: object) => {
    if (!file || !walletId) {
      setError('Pilih file CSV/Excel dan dompet tujuan terlebih dahulu.')
      return
    }
    setLoading(true)
    setError(null)
    setSuccess(null)

    const formData = new FormData()
    formData.append('file', file)
    formData.append('wallet_id', String(walletId))
    formData.append('bank_format', bankFormat)
    if (customMapping) {
      formData.append('column_mapping', JSON.stringify(customMapping))
    }

    try {
      const res = await fetch('/api/import-batches/preview', {
        method: 'POST',
        body: formData,
        credentials: 'include',
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body?.detail || 'Gagal membaca file mutasi.')
      }
      const data = await res.json()
      setDetectedFormat(data.detected_format)
      setHeaders(data.headers || [])
      const enriched: ImportPreviewRow[] = (data.rows || []).map(
        (r: Omit<ImportPreviewRow, 'selected' | 'to_wallet_id'>) => ({
          ...r,
          selected: !r.is_duplicate,
          to_wallet_id: r.suggested_transfer_wallet_id,
        }),
      )
      setRows(enriched)
      if (enriched.length === 0 && (data.headers || []).length > 0) {
        setShowMapper(true)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memproses file.')
    } finally {
      setLoading(false)
    }
  }

  const updateRow = (idx: number, patch: Partial<ImportPreviewRow>) => {
    setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)))
  }

  const handleCommit = async () => {
    const selectedRows = rows.filter((r) => r.selected)
    if (selectedRows.length === 0) {
      setError('Pilih minimal satu baris untuk diimpor.')
      return
    }
    setCommitting(true)
    setError(null)
    setSuccess(null)
    try {
      const res = await apiFetch<ImportBatch>('/api/import-batches/commit', {
        method: 'POST',
        body: JSON.stringify({
          filename: file?.name || 'mutasi.csv',
          bank_format: detectedFormat || 'lainnya',
          wallet_id: walletId,
          total_rows: rows.length,
          rows: selectedRows.map((r) => ({
            date: r.date,
            description: r.description,
            amount: r.amount,
            type: r.type,
            category_id: r.type === 'transfer' ? null : r.category_id,
            to_wallet_id: r.type === 'transfer' ? r.to_wallet_id : null,
            import_hash: r.import_hash,
          })),
        }),
      })
      setSuccess(`Berhasil mengimpor ${res.imported_rows} transaksi (Batch #${res.id}).`)
      setRows([])
      setFile(null)
      loadBatches()
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan impor mutasi.')
    } finally {
      setCommitting(false)
    }
  }

  const handleRevert = async (batchId: number) => {
    try {
      await apiFetch(`/api/import-batches/${batchId}/revert`, { method: 'POST' })
      setSuccess(`Batch impor #${batchId} berhasil dibatalkan.`)
      loadBatches()
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal membatalkan batch impor.')
    }
  }

  const selectedCount = rows.filter((r) => r.selected).length
  const dupCount = rows.filter((r) => r.is_duplicate).length

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Impor Mutasi Bank</h1>
        <p className="mt-0.5 text-sm text-muted">
          Unggah CSV/Excel mutasi BCA atau Mandiri. Sistem otomatis menebak kategori, mendeteksi duplikat, dan menyarankan transfer.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}
      {success && (
        <div className="flex items-center gap-2 rounded-xl border border-income/40 bg-income/10 px-4 py-3 text-sm text-income">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {success}
        </div>
      )}

      {/* Langkah 1: Unggah */}
      <div className="card-surface rounded-2xl p-5 space-y-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-muted">File Mutasi (CSV / XLSX)</label>
            <input
              type="file"
              accept=".csv,.xlsx,.xlsm"
              onChange={(e) => {
                setFile(e.target.files?.[0] || null)
                setRows([])
                setDetectedFormat(null)
              }}
              className="w-full rounded-xl border border-border bg-bg px-3 py-1.5 text-sm text-text file:mr-3 file:rounded-lg file:border-0 file:bg-accent file:px-3 file:py-1 file:text-xs file:font-bold file:text-accent-text"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Dompet Rekening</label>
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

          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Format Bank</label>
            <select
              value={bankFormat}
              onChange={(e) => setBankFormat(e.target.value)}
              className="w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
            >
              <option value="auto">Deteksi Otomatis</option>
              <option value="bca">BCA</option>
              <option value="mandiri">Mandiri</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={loading || !file}
            onClick={() => runPreview()}
            className="inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover disabled:opacity-50"
          >
            <FileUp className="h-4 w-4" />
            {loading ? 'Membaca file...' : 'Pratinjau Mutasi'}
          </button>

          {headers.length > 0 && (
            <button
              type="button"
              onClick={() => setShowMapper((s) => !s)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-border px-3.5 py-2 text-xs font-semibold text-muted hover:text-text"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Petakan kolom manual
            </button>
          )}
        </div>

        {showMapper && headers.length > 0 && (
          <div className="rounded-xl border border-border bg-surface-elevated/60 p-4 space-y-3">
            <div className="text-xs font-semibold text-muted">Pilih kolom sesuai file Anda:</div>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <select value={dateCol} onChange={(e) => setDateCol(Number(e.target.value))} className="rounded-lg border border-border bg-bg px-2.5 py-1.5 text-xs">
                {headers.map((h, i) => <option key={i} value={i}>Tanggal: {h || `Kolom ${i + 1}`}</option>)}
              </select>
              <select value={descCol} onChange={(e) => setDescCol(Number(e.target.value))} className="rounded-lg border border-border bg-bg px-2.5 py-1.5 text-xs">
                {headers.map((h, i) => <option key={i} value={i}>Deskripsi: {h || `Kolom ${i + 1}`}</option>)}
              </select>
              <select value={amountCol} onChange={(e) => setAmountCol(Number(e.target.value))} className="rounded-lg border border-border bg-bg px-2.5 py-1.5 text-xs">
                {headers.map((h, i) => <option key={i} value={i}>Nominal: {h || `Kolom ${i + 1}`}</option>)}
              </select>
              <select value={typeCol} onChange={(e) => setTypeCol(e.target.value)} className="rounded-lg border border-border bg-bg px-2.5 py-1.5 text-xs">
                <option value="">DB/CR: Otomatis</option>
                {headers.map((h, i) => <option key={i} value={i}>DB/CR: {h || `Kolom ${i + 1}`}</option>)}
              </select>
            </div>
            <button
              type="button"
              onClick={() =>
                runPreview({
                  date_col: dateCol,
                  desc_col: descCol,
                  amount_col: amountCol,
                  type_col: typeCol === '' ? null : Number(typeCol),
                })
              }
              className="rounded-lg bg-accent px-4 py-1.5 text-xs font-bold text-accent-text hover:bg-accent-hover"
            >
              Terapkan Pemetaan
            </button>
          </div>
        )}
      </div>

      {/* Langkah 2: Pratinjau & Tinjau */}
      {rows.length > 0 && (
        <div className="card-surface overflow-hidden rounded-2xl">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border p-4">
            <div className="text-sm">
              Format: <strong className="uppercase text-accent">{detectedFormat}</strong> ·{' '}
              <strong>{selectedCount}</strong>/{rows.length} dipilih
              {dupCount > 0 && (
                <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-danger/15 px-2.5 py-0.5 text-xs font-semibold text-danger">
                  <AlertTriangle className="h-3 w-3" /> {dupCount} duplikat terdeteksi
                </span>
              )}
            </div>
            <button
              type="button"
              disabled={committing || selectedCount === 0}
              onClick={handleCommit}
              className="rounded-xl bg-accent px-5 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover disabled:opacity-50"
            >
              {committing ? 'Menyimpan...' : `Konfirmasi & Impor (${selectedCount})`}
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-elevated/60 text-left text-muted">
                  <th className="px-3 py-2.5">Pilih</th>
                  <th className="px-3 py-2.5">Tanggal</th>
                  <th className="px-3 py-2.5">Deskripsi</th>
                  <th className="px-3 py-2.5">Jenis</th>
                  <th className="px-3 py-2.5">Kategori / Tujuan</th>
                  <th className="px-3 py-2.5 text-right">Nominal</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, idx) => (
                  <tr
                    key={r.row_index}
                    className={`border-b border-border/50 last:border-0 ${
                      r.is_duplicate ? 'bg-danger/5 opacity-80' : ''
                    }`}
                  >
                    <td className="px-3 py-2.5">
                      <input
                        type="checkbox"
                        checked={r.selected}
                        onChange={(e) => updateRow(idx, { selected: e.target.checked })}
                      />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 text-muted">
                      {formatShortDate(r.date)}
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="font-semibold text-text">{r.description}</div>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {r.is_duplicate && (
                          <span className="rounded-full bg-danger/15 px-2 py-0.5 text-[10px] font-semibold text-danger">
                            Duplikat: {r.duplicate_reason}
                          </span>
                        )}
                        {r.suggested_transfer_wallet_name && r.type !== 'transfer' && (
                          <button
                            type="button"
                            onClick={() =>
                              updateRow(idx, {
                                type: 'transfer',
                                to_wallet_id: r.suggested_transfer_wallet_id,
                              })
                            }
                            className="inline-flex items-center gap-1 rounded-full bg-accent/15 px-2 py-0.5 text-[10px] font-semibold text-accent hover:bg-accent/25"
                          >
                            <ArrowLeftRight className="h-2.5 w-2.5" />
                            Saran: Transfer ke {r.suggested_transfer_wallet_name}
                          </button>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2.5">
                      <select
                        value={r.type}
                        onChange={(e) =>
                          updateRow(idx, { type: e.target.value as TransactionType })
                        }
                        className="rounded-lg border border-border bg-bg px-2 py-1 text-xs"
                      >
                        <option value="keluar">Keluar</option>
                        <option value="masuk">Masuk</option>
                        <option value="transfer">Transfer</option>
                      </select>
                    </td>
                    <td className="px-3 py-2.5">
                      {r.type === 'transfer' ? (
                        <select
                          value={r.to_wallet_id || ''}
                          onChange={(e) =>
                            updateRow(idx, { to_wallet_id: Number(e.target.value) })
                          }
                          className="rounded-lg border border-border bg-bg px-2 py-1 text-xs"
                        >
                          <option value="">Pilih dompet tujuan</option>
                          {wallets
                            .filter((w) => w.id !== walletId)
                            .map((w) => (
                              <option key={w.id} value={w.id}>
                                {w.name}
                              </option>
                            ))}
                        </select>
                      ) : (
                        <select
                          value={r.category_id || ''}
                          onChange={(e) =>
                            updateRow(idx, {
                              category_id: e.target.value ? Number(e.target.value) : null,
                            })
                          }
                          className="rounded-lg border border-border bg-bg px-2 py-1 text-xs"
                        >
                          <option value="">Tanpa kategori</option>
                          {categories
                            .filter((c) => c.type === r.type)
                            .map((c) => (
                              <option key={c.id} value={c.id}>
                                {c.name}
                              </option>
                            ))}
                        </select>
                      )}
                    </td>
                    <td
                      className={`whitespace-nowrap px-3 py-2.5 text-right font-bold tabular-nums ${
                        r.type === 'transfer'
                          ? 'text-muted'
                          : r.type === 'masuk'
                            ? 'text-income'
                            : 'text-expense'
                      }`}
                    >
                      {formatRupiah(r.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Riwayat Batch Impor */}
      <div className="card-surface rounded-2xl p-5 space-y-3">
        <h2 className="text-base font-bold">Riwayat Batch Impor</h2>
        {batches.length === 0 ? (
          <p className="py-4 text-center text-sm text-muted">Belum ada riwayat impor mutasi.</p>
        ) : (
          <div className="space-y-2">
            {batches.map((b) => (
              <div
                key={b.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface-elevated/40 px-4 py-3 text-sm"
              >
                <div>
                  <div className="font-semibold">
                    #{b.id} · {b.filename}{' '}
                    <span className="ml-1 rounded-full bg-surface px-2 py-0.5 text-[10px] uppercase text-muted">
                      {b.bank_format}
                    </span>
                  </div>
                  <div className="text-xs text-muted">
                    {b.imported_rows} diimpor · {b.skipped_rows} dilewati · Status:{' '}
                    <strong className={b.status === 'reverted' ? 'text-danger' : 'text-income'}>
                      {b.status === 'reverted' ? 'Dibatalkan' : 'Selesai'}
                    </strong>
                  </div>
                </div>
                {b.status !== 'reverted' && (
                  <button
                    type="button"
                    onClick={() => handleRevert(b.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-xs font-semibold text-danger hover:bg-danger/10"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Batalkan Batch
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
