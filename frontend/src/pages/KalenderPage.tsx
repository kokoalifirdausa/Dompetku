import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowDown,
  ArrowUp,
  CalendarClock,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Plus,
} from 'lucide-react'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type { SummaryResponse, Transaction, TransactionListResponse } from '../types'
import {
  diffDaysInclusive,
  formatCompactRupiah,
  formatRupiah,
  formatShortDate,
  todayJakartaISO,
} from '../utils/format'

interface RecurringBill {
  id: number
  name: string
  type: 'masuk' | 'keluar' | 'transfer'
  amount: number
  wallet_id: number
  wallet_name: string | null
  category_name: string | null
  frequency: string
  next_run_date: string
  is_active: boolean
}

interface BudgetSummaryItem {
  monthly_limit: number
  spent: number
}

const MONTH_NAMES = [
  'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
  'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember',
]
const DAY_LABELS = ['SEN', 'SEL', 'RAB', 'KAM', 'JUM', 'SAB', 'MIN']

function dueLabel(nextRunISO: string, todayISO: string): { text: string; urgent: boolean } {
  const diff = diffDaysInclusive(todayISO, nextRunISO) - 1
  if (diff < 0) return { text: `terlambat ${Math.abs(diff)} hari`, urgent: true }
  if (diff === 0) return { text: 'jatuh tempo hari ini', urgent: true }
  if (diff === 1) return { text: 'jatuh tempo besok', urgent: true }
  return { text: `jatuh tempo ${diff} hari lagi`, urgent: diff <= 3 }
}

export function KalenderPage({
  refreshKey,
  onChanged,
}: {
  refreshKey: number
  onChanged: () => void
}) {
  const { privacyMode } = useApp()
  const todayISO = todayJakartaISO()
  const [year, setYear] = useState(Number(todayISO.slice(0, 4)))
  const [month, setMonth] = useState(Number(todayISO.slice(5, 7)))
  const [selectedDayISO, setSelectedDayISO] = useState<string>(todayISO)

  const [summary, setSummary] = useState<SummaryResponse | null>(null)
  const [bills, setBills] = useState<RecurringBill[]>([])
  const [budgets, setBudgets] = useState<BudgetSummaryItem[]>([])
  const [monthTxs, setMonthTxs] = useState<Transaction[]>([])
  const [payingId, setPayingId] = useState<number | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const shiftMonth = (delta: -1 | 1) => {
    const dt = new Date(Date.UTC(year, month - 1 + delta, 1))
    setYear(dt.getUTCFullYear())
    setMonth(dt.getUTCMonth() + 1)
  }

  const loadData = useCallback(async () => {
    setError(null)
    const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate()
    const start = `${year}-${String(month).padStart(2, '0')}-01`
    const end = `${year}-${String(month).padStart(2, '0')}-${String(lastDay).padStart(2, '0')}`
    try {
      const [sumRes, recRes, budRes, txRes] = await Promise.all([
        apiFetch<SummaryResponse>(`/api/analytics/summary?start_date=${start}&end_date=${end}`),
        apiFetch<RecurringBill[]>('/api/recurring'),
        apiFetch<BudgetSummaryItem[]>(`/api/budgets?year=${year}&month=${month}`),
        apiFetch<TransactionListResponse>(
          `/api/transactions?start_date=${start}&end_date=${end}&limit=500`,
        ),
      ])
      setSummary(sumRes)
      setBills(recRes.filter((r) => r.is_active))
      setBudgets(budRes)
      setMonthTxs(txRes.items)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat kalender tagihan.')
    }
  }, [year, month])

  useEffect(() => {
    loadData()
  }, [loadData, refreshKey])

  const handlePay = async (bill: RecurringBill) => {
    setPayingId(bill.id)
    setError(null)
    setFeedback(null)
    try {
      await apiFetch(`/api/recurring/${bill.id}/pay`, { method: 'POST' })
      setFeedback(`Tagihan "${bill.name}" (${formatRupiah(bill.amount, privacyMode)}) berhasil dibayar & dicatat!`)
      onChanged()
      loadData()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal membayar tagihan.')
    } finally {
      setPayingId(null)
    }
  }

  // Hitung total anggaran % & tagihan belum lunas bulan ini
  const totalBudgetLimit = budgets.reduce((a, b) => a + b.monthly_limit, 0)
  const totalBudgetSpent = budgets.reduce((a, b) => a + b.spent, 0)
  const budgetPercent =
    totalBudgetLimit > 0 ? Math.round((totalBudgetSpent / totalBudgetLimit) * 100) : 0

  const monthPrefix = `${year}-${String(month).padStart(2, '0')}`
  const unpaidBillsThisMonth = bills.filter(
    (b) => b.type === 'keluar' && b.next_run_date.startsWith(monthPrefix),
  )
  const totalUnpaidThisMonth = unpaidBillsThisMonth.reduce((a, b) => a + b.amount, 0)

  // Tagihan terdekat (maks 3 teratas berdasarkan next_run_date)
  const upcomingBills = useMemo(
    () =>
      [...bills]
        .filter((b) => b.type === 'keluar')
        .sort((a, b) => a.next_run_date.localeCompare(b.next_run_date))
        .slice(0, 4),
    [bills],
  )

  // Map net per tanggal & tagihan per tanggal
  const netByDate = useMemo(() => {
    const map: Record<string, number> = {}
    for (const tx of monthTxs) {
      if (tx.type === 'transfer') continue
      map[tx.date] = (map[tx.date] || 0) + (tx.type === 'masuk' ? tx.amount : -tx.amount)
    }
    return map
  }, [monthTxs])

  const billsByDate = useMemo(() => {
    const map: Record<string, RecurringBill[]> = {}
    for (const b of bills) {
      if (!map[b.next_run_date]) map[b.next_run_date] = []
      map[b.next_run_date].push(b)
    }
    return map
  }, [bills])

  // Susun grid kalender (mulai Senin)
  const calendarCells = useMemo(() => {
    const first = new Date(Date.UTC(year, month - 1, 1))
    const daysInMonth = new Date(Date.UTC(year, month, 0)).getUTCDate()
    // JS getUTCDay(): 0=Min, 1=Sen, ..., 6=Sab -> konversi ke 0=Sen..6=Min
    const startOffset = (first.getUTCDay() + 6) % 7
    const cells: ({ iso: string; day: number } | null)[] = []
    for (let i = 0; i < startOffset; i++) cells.push(null)
    for (let d = 1; d <= daysInMonth; d++) {
      cells.push({
        iso: `${year}-${String(month).padStart(2, '0')}-${String(d).padStart(2, '0')}`,
        day: d,
      })
    }
    return cells
  }, [year, month])

  const selectedDayBills = billsByDate[selectedDayISO] || []
  const selectedDayTxs = monthTxs.filter((tx) => tx.date === selectedDayISO)

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Kalender Tagihan</h1>
          <p className="mt-0.5 text-sm text-muted">
            Pantau jadwal langganan, arus kas harian, dan bayar tagihan dalam sekali klik.
          </p>
        </div>

        <div className="flex items-center gap-2">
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
          <Link
            to="/rutin"
            className="inline-flex items-center gap-1.5 rounded-full bg-accent px-4 py-2 text-xs font-bold text-accent-text hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" />
            Tagihan Baru
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}
      {feedback && (
        <div className="flex items-center gap-2 rounded-xl border border-income/40 bg-income/10 px-4 py-3 text-sm text-income">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {feedback}
        </div>
      )}

      {/* Ringkasan Atas: Pemasukan, Pengeluaran, Anggaran %, Tagihan belum lunas */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card-surface rounded-2xl p-4">
          <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
            <ArrowDown className="h-3.5 w-3.5 text-income" /> Pemasukan
          </div>
          <div className="mt-1.5 text-xl font-extrabold tabular-nums text-income">
            {formatRupiah(summary?.income.current ?? 0, privacyMode)}
          </div>
        </div>

        <div className="card-surface rounded-2xl p-4">
          <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
            <ArrowUp className="h-3.5 w-3.5 text-expense" /> Pengeluaran
          </div>
          <div className="mt-1.5 text-xl font-extrabold tabular-nums text-expense">
            {formatRupiah(summary?.expense.current ?? 0, privacyMode)}
          </div>
        </div>

        <div className="card-surface rounded-2xl p-4">
          <div className="flex items-center justify-between text-xs font-medium text-muted">
            <span>Anggaran</span>
            <span className="font-bold text-text">{budgetPercent}%</span>
          </div>
          <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-surface-elevated">
            <div
              className="h-full rounded-full transition-all"
              style={{
                width: `${Math.min(budgetPercent, 100)}%`,
                backgroundColor:
                  budgetPercent >= 100
                    ? 'var(--danger)'
                    : budgetPercent >= 80
                      ? 'var(--expense)'
                      : 'var(--accent)',
              }}
            />
          </div>
          <div className="mt-1.5 text-[11px] text-muted tabular-nums">
            {totalBudgetLimit > 0
              ? `${formatRupiah(totalBudgetSpent, privacyMode)} / ${formatRupiah(totalBudgetLimit, privacyMode)}`
              : 'Belum ada anggaran'}
          </div>
        </div>

        <div className="card-surface rounded-2xl p-4">
          <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
            <CalendarClock className="h-3.5 w-3.5 text-accent" /> Tagihan belum lunas
          </div>
          <div className="mt-1.5 text-xl font-extrabold tabular-nums text-text">
            {formatRupiah(totalUnpaidThisMonth, privacyMode)}
          </div>
          <div className="mt-0.5 text-[11px] text-muted">
            {unpaidBillsThisMonth.length} tagihan bulan ini
          </div>
        </div>
      </div>

      {/* Daftar Tagihan Terdekat */}
      {upcomingBills.length > 0 && (
        <div className="card-surface divide-y divide-border/70 rounded-2xl">
          {upcomingBills.map((bill) => {
            const info = dueLabel(bill.next_run_date, todayISO)
            return (
              <div
                key={bill.id}
                className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5"
              >
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/15 text-sm font-extrabold text-accent">
                    {bill.name.slice(0, 2).toUpperCase()}
                  </div>
                  <div>
                    <div className="text-sm font-bold">{bill.name}</div>
                    <div
                      className={`text-xs ${
                        info.urgent ? 'font-semibold text-expense' : 'text-muted'
                      }`}
                    >
                      {info.text} · {formatShortDate(bill.next_run_date)} · {bill.wallet_name || '-'}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-extrabold tabular-nums">
                    {formatRupiah(bill.amount, privacyMode)}
                  </span>
                  <button
                    type="button"
                    disabled={payingId === bill.id}
                    onClick={() => handlePay(bill)}
                    className="rounded-full border border-accent/40 bg-accent/15 px-3.5 py-1 text-xs font-bold text-accent transition hover:bg-accent hover:text-accent-text disabled:opacity-50"
                  >
                    {payingId === bill.id ? '...' : 'Bayar'}
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* Grid Kalender Bulanan */}
      <div className="card-surface rounded-2xl p-4 sm:p-5">
        <div className="mb-2 grid grid-cols-7 text-center text-[11px] font-bold tracking-wider text-muted">
          {DAY_LABELS.map((d) => (
            <div key={d} className="py-1">
              {d}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-7 gap-1 sm:gap-1.5">
          {calendarCells.map((cell, idx) => {
            if (!cell) {
              return <div key={`empty-${idx}`} className="min-h-[60px] rounded-xl sm:min-h-[76px]" />
            }
            const isToday = cell.iso === todayISO
            const isSelected = cell.iso === selectedDayISO
            const dayNet = netByDate[cell.iso] || 0
            const dayBills = billsByDate[cell.iso] || []

            return (
              <button
                key={cell.iso}
                type="button"
                onClick={() => setSelectedDayISO(cell.iso)}
                className={`flex min-h-[60px] flex-col items-center justify-between rounded-xl border p-1.5 text-center transition sm:min-h-[76px] sm:p-2 ${
                  isSelected
                    ? 'border-accent bg-accent/12 ring-1 ring-accent'
                    : 'border-border/50 bg-surface-elevated/30 hover:border-border-strong hover:bg-surface-elevated/60'
                }`}
              >
                <span
                  className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${
                    isToday ? 'bg-accent text-accent-text' : 'text-text'
                  }`}
                >
                  {cell.day}
                </span>

                <div className="w-full space-y-0.5">
                  {dayNet !== 0 && (
                    <div
                      className={`truncate text-[10px] font-bold tabular-nums ${
                        dayNet > 0 ? 'text-income' : 'text-expense'
                      }`}
                    >
                      {dayNet > 0 ? '+' : ''}
                      {formatCompactRupiah(dayNet, privacyMode)}
                    </div>
                  )}

                  {dayBills.length > 0 && (
                    <div className="flex items-center justify-center gap-0.5">
                      {dayBills.slice(0, 3).map((b) => (
                        <span
                          key={b.id}
                          className="h-2 w-2 rounded-full bg-danger"
                          title={`Tagihan: ${b.name} (${formatRupiah(b.amount)})`}
                        />
                      ))}
                    </div>
                  )}
                </div>
              </button>
            )
          })}
        </div>
      </div>

      {/* Detail Tanggal Terpilih */}
      <div className="card-surface rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-bold">
          Rincian tanggal {formatShortDate(selectedDayISO)}
        </h2>

        {selectedDayBills.length === 0 && selectedDayTxs.length === 0 ? (
          <p className="py-4 text-center text-sm text-muted">
            Tidak ada tagihan atau transaksi pada tanggal ini.
          </p>
        ) : (
          <div className="space-y-2">
            {selectedDayBills.map((bill) => (
              <div
                key={`b-${bill.id}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-danger/30 bg-danger/10 px-4 py-2.5 text-sm"
              >
                <div>
                  <span className="font-bold">{bill.name}</span>
                  <span className="ml-2 text-xs text-muted">Tagihan jatuh tempo · {bill.wallet_name}</span>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="font-bold tabular-nums">{formatRupiah(bill.amount, privacyMode)}</span>
                  <button
                    type="button"
                    disabled={payingId === bill.id}
                    onClick={() => handlePay(bill)}
                    className="rounded-full bg-accent px-3 py-1 text-xs font-bold text-accent-text hover:bg-accent-hover disabled:opacity-50"
                  >
                    Bayar
                  </button>
                </div>
              </div>
            ))}

            {selectedDayTxs.map((tx) => (
              <div
                key={`t-${tx.id}`}
                className="flex items-center justify-between rounded-xl border border-border bg-surface-elevated/40 px-4 py-2.5 text-sm"
              >
                <div>
                  <div className="font-semibold">{tx.note || tx.category_name || tx.type}</div>
                  <div className="text-xs text-muted">
                    {tx.category_name || 'Transfer'} · {tx.wallet_name}
                  </div>
                </div>
                <span
                  className={`font-bold tabular-nums ${
                    tx.type === 'transfer'
                      ? 'text-muted'
                      : tx.type === 'masuk'
                        ? 'text-income'
                        : 'text-expense'
                  }`}
                >
                  {tx.type === 'masuk' ? '+ ' : tx.type === 'keluar' ? '- ' : ''}
                  {formatRupiah(tx.amount, privacyMode)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
