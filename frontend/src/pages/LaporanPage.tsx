import { useCallback, useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, Download } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { CategoryBreakdownResponse, SummaryResponse, TransactionListResponse } from '../types'
import { formatRupiah, formatShortDate, todayJakartaISO } from '../utils/format'

const MONTH_NAMES = [
  'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
  'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember',
]

export function LaporanPage({ refreshKey }: { refreshKey: number }) {
  const { privacyMode } = useApp()
  const today = todayJakartaISO()
  const [year, setYear] = useState(Number(today.slice(0, 4)))
  const [month, setMonth] = useState(Number(today.slice(5, 7)))

  const [summary, setSummary] = useState<SummaryResponse | null>(null)
  const [breakdown, setBreakdown] = useState<CategoryBreakdownResponse | null>(null)
  const [topExpenses, setTopExpenses] = useState<TransactionListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const shiftMonth = (delta: -1 | 1) => {
    const dt = new Date(Date.UTC(year, month - 1 + delta, 1))
    setYear(dt.getUTCFullYear())
    setMonth(dt.getUTCMonth() + 1)
  }

  const loadReport = useCallback(async () => {
    setLoading(true)
    setError(null)
    const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate()
    const start = `${year}-${String(month).padStart(2, '0')}-01`
    const end = `${year}-${String(month).padStart(2, '0')}-${String(lastDay).padStart(2, '0')}`
    try {
      const [sumRes, bdRes, txRes] = await Promise.all([
        apiFetch<SummaryResponse>(`/api/analytics/summary?start_date=${start}&end_date=${end}`),
        apiFetch<CategoryBreakdownResponse>(
          `/api/analytics/categories?type=keluar&start_date=${start}&end_date=${end}`,
        ),
        apiFetch<TransactionListResponse>(
          `/api/transactions?type=keluar&start_date=${start}&end_date=${end}&limit=500`,
        ),
      ])
      setSummary(sumRes)
      setBreakdown(bdRes)
      const sorted = [...txRes.items].sort((a, b) => b.amount - a.amount).slice(0, 5)
      setTopExpenses({ ...txRes, items: sorted })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat laporan bulanan.')
    } finally {
      setLoading(false)
    }
  }, [year, month])

  useEffect(() => {
    loadReport()
  }, [loadReport, refreshKey])

  const exportPdf = () => {
    window.open(
      `/api/analytics/monthly-report/pdf?year=${year}&month=${month}`,
      '_blank',
      'noopener,noreferrer',
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Laporan Bulanan</h1>
          <p className="mt-0.5 text-sm text-muted">
            Ringkasan keuangan, perbandingan bulan lalu, dan 5 pengeluaran terbesar.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2 py-1 text-sm font-semibold">
            <button
              type="button"
              onClick={() => shiftMonth(-1)}
              className="rounded-full p-1 text-muted hover:bg-surface-elevated hover:text-text"
              aria-label="Bulan sebelumnya"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="min-w-[130px] text-center">
              {MONTH_NAMES[month - 1]} {year}
            </span>
            <button
              type="button"
              onClick={() => shiftMonth(1)}
              className="rounded-full p-1 text-muted hover:bg-surface-elevated hover:text-text"
              aria-label="Bulan berikutnya"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>

          <button
            type="button"
            onClick={exportPdf}
            className="inline-flex items-center gap-1.5 rounded-full bg-accent px-4 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover"
          >
            <Download className="h-4 w-4" />
            Ekspor PDF
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="card-surface rounded-2xl p-5">
          <div className="text-xs font-medium text-muted">Total Pemasukan</div>
          <div className="mt-1.5 text-2xl font-extrabold tabular-nums text-income">
            {loading && !summary ? '...' : formatRupiah(summary?.income.current ?? 0, privacyMode)}
          </div>
          <div className="mt-1 text-xs text-muted tabular-nums">
            Bulan lalu: {formatRupiah(summary?.income.previous ?? 0, privacyMode)}
          </div>
        </div>

        <div className="card-surface rounded-2xl p-5">
          <div className="text-xs font-medium text-muted">Total Pengeluaran</div>
          <div className="mt-1.5 text-2xl font-extrabold tabular-nums text-expense">
            {loading && !summary ? '...' : formatRupiah(summary?.expense.current ?? 0, privacyMode)}
          </div>
          <div className="mt-1 text-xs text-muted tabular-nums">
            Bulan lalu: {formatRupiah(summary?.expense.previous ?? 0, privacyMode)}
          </div>
        </div>

        <div className="card-surface rounded-2xl p-5">
          <div className="text-xs font-medium text-muted">Selisih Bersih</div>
          <div
            className={`mt-1.5 text-2xl font-extrabold tabular-nums ${
              (summary?.net.current ?? 0) >= 0 ? 'text-income' : 'text-danger'
            }`}
          >
            {loading && !summary ? '...' : formatRupiah(summary?.net.current ?? 0, privacyMode)}
          </div>
          <div className="mt-1 text-xs text-muted tabular-nums">
            Bulan lalu: {formatRupiah(summary?.net.previous ?? 0, privacyMode)}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="card-surface rounded-2xl p-5">
          <h2 className="mb-3 text-base font-bold">Pengeluaran per Kategori</h2>
          {breakdown && breakdown.items.length > 0 ? (
            <div className="space-y-3">
              {breakdown.items.map((item) => (
                <div key={`${item.category_id}-${item.category_name}`} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold">{item.category_name}</span>
                    <span className="tabular-nums text-muted">
                      <strong className="text-text">{formatRupiah(item.amount, privacyMode)}</strong> ({item.percent.toFixed(0)}%)
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-surface-elevated">
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${Math.min(item.percent, 100)}%`,
                        backgroundColor: item.category_color || '#6366f1',
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-8 text-center text-sm text-muted">Belum ada pengeluaran bulan ini.</p>
          )}
        </div>

        <div className="card-surface rounded-2xl p-5">
          <h2 className="mb-3 text-base font-bold">5 Pengeluaran Terbesar</h2>
          {topExpenses && topExpenses.items.length > 0 ? (
            <div className="space-y-2.5">
              {topExpenses.items.map((tx, idx) => (
                <div
                  key={tx.id}
                  className="flex items-center justify-between rounded-xl border border-border bg-surface-elevated/40 px-3.5 py-2.5"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/15 text-xs font-bold text-accent">
                      {idx + 1}
                    </span>
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold">
                        {tx.note || tx.category_name || 'Pengeluaran'}
                      </div>
                      <div className="text-[11px] text-muted">
                        {formatShortDate(tx.date)} · {tx.category_name || '-'} · {tx.wallet_name || '-'}
                      </div>
                    </div>
                  </div>
                  <span className="shrink-0 text-sm font-bold tabular-nums text-expense">
                    {formatRupiah(tx.amount, privacyMode)}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-8 text-center text-sm text-muted">Belum ada pengeluaran bulan ini.</p>
          )}
        </div>
      </div>
    </div>
  )
}
