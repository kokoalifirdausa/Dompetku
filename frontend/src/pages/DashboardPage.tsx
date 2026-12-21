import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowDown,
  ArrowLeftRight,
  ArrowUp,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Lightbulb,
  Table2,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiFetch } from '../api/client'
import { useApp } from '../context/AppContext'
import type {
  CashflowResponse,
  CategoryBreakdownResponse,
  CategoryType,
  Granularity,
  InsightsResponse,
  SavingsGoal,
  SummaryResponse,
  TransactionListResponse,
  TransactionType,
  Wallet,
} from '../types'
import {
  diffDaysInclusive,
  formatCompactRupiah,
  formatRelativeDate,
  formatRupiah,
  formatShortDate,
  getGreeting,
  getRangeForGranularity,
  shiftAnchor,
  todayJakartaISO,
} from '../utils/format'

interface DashboardPageProps {
  wallets: Wallet[]
  refreshKey: number
  onOpenModal: (type: TransactionType) => void
}

const GRANULARITY_TABS: { key: Granularity; label: string }[] = [
  { key: 'harian', label: 'Harian' },
  { key: 'mingguan', label: 'Mingguan' },
  { key: 'bulanan', label: 'Bulanan' },
  { key: 'tahunan', label: 'Tahunan' },
]

function ChangeBadge({ value, invert = false }: { value: number | null; invert?: boolean }) {
  if (value === null) return <span className="text-xs text-muted">Data baru</span>
  const isUp = value > 0
  const isZero = value === 0
  if (isZero) return <span className="text-xs text-muted">0% dr periode lalu</span>
  const good = invert ? !isUp : isUp
  return (
    <span
      className={`inline-flex items-center gap-0.5 text-xs font-semibold ${
        good ? 'text-income' : 'text-danger'
      }`}
    >
      {isUp ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />}
      {Math.abs(value).toFixed(0)}% dr periode lalu
    </span>
  )
}

export function DashboardPage({ wallets, refreshKey, onOpenModal }: DashboardPageProps) {
  const { privacyMode, togglePrivacy } = useApp()
  const [granularity, setGranularity] = useState<Granularity>('harian')
  const [anchorISO, setAnchorISO] = useState<string>(todayJakartaISO())
  const [selectedWalletId, setSelectedWalletId] = useState<string>('')
  const [categoryTab, setCategoryTab] = useState<CategoryType>('keluar')
  const [selectedCategoryId, setSelectedCategoryId] = useState<number | null>(null)
  const [showTable, setShowTable] = useState(true)

  const [summary, setSummary] = useState<SummaryResponse | null>(null)
  const [cashflow, setCashflow] = useState<CashflowResponse | null>(null)
  const [breakdown, setBreakdown] = useState<CategoryBreakdownResponse | null>(null)
  const [recent, setRecent] = useState<TransactionListResponse | null>(null)
  const [goals, setGoals] = useState<SavingsGoal[]>([])
  const [insights, setInsights] = useState<InsightsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const range = useMemo(
    () => getRangeForGranularity(granularity, anchorISO),
    [granularity, anchorISO],
  )
  const rangeDays = diffDaysInclusive(range.start, range.end)
  const useLineChart = rangeDays > 14
  const cashflowGranularity: Granularity =
    granularity === 'harian' ? 'harian' : granularity === 'tahunan' ? 'bulanan' : 'mingguan'

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    const baseParams = new URLSearchParams({
      start_date: range.start,
      end_date: range.end,
    })
    if (selectedWalletId) baseParams.set('wallet_id', selectedWalletId)

    const cfParams = new URLSearchParams(baseParams)
    cfParams.set('granularity', cashflowGranularity)

    const catParams = new URLSearchParams(baseParams)
    catParams.set('type', categoryTab)

    const txParams = new URLSearchParams({ limit: '8' })
    if (selectedWalletId) txParams.set('wallet_id', selectedWalletId)
    if (selectedCategoryId !== null) txParams.set('category_id', String(selectedCategoryId))

    try {
      const [sumRes, cfRes, catRes, txRes, goalRes, insRes] = await Promise.all([
        apiFetch<SummaryResponse>(`/api/analytics/summary?${baseParams}`),
        apiFetch<CashflowResponse>(`/api/analytics/cashflow?${cfParams}`),
        apiFetch<CategoryBreakdownResponse>(`/api/analytics/categories?${catParams}`),
        apiFetch<TransactionListResponse>(`/api/transactions?${txParams}`),
        apiFetch<SavingsGoal[]>('/api/savings-goals'),
        apiFetch<InsightsResponse>(`/api/analytics/insights?${baseParams}`),
      ])
      setSummary(sumRes)
      setCashflow(cfRes)
      setBreakdown(catRes)
      setRecent(txRes)
      setGoals(goalRes)
      setInsights(insRes)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat ringkasan.')
    } finally {
      setLoading(false)
    }
  }, [range.start, range.end, selectedWalletId, cashflowGranularity, categoryTab, selectedCategoryId])

  useEffect(() => {
    loadData()
  }, [loadData, refreshKey])

  const chartData = useMemo(
    () =>
      (cashflow?.points || []).map((p) => ({
        ...p,
        shortLabel:
          cashflowGranularity === 'harian'
            ? formatShortDate(p.start_date)
            : cashflowGranularity === 'bulanan'
              ? p.label.slice(5)
              : formatShortDate(p.start_date),
      })),
    [cashflow, cashflowGranularity],
  )

  const netPositive = (summary?.net.current ?? 0) >= 0

  return (
    <div className="space-y-5">
      {/* Header: Salam & Aksi Cepat */}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight md:text-[28px]">
            {getGreeting()}
          </h1>
          <p className="mt-0.5 text-sm text-muted">
            Gambaran keuangan pribadimu. Klik irisan kategori untuk menyaring transaksi terbaru.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={togglePrivacy}
            className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-2 text-xs font-semibold text-muted hover:text-text md:hidden"
          >
            {privacyMode ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
            {privacyMode ? 'Tampilkan' : 'Privasi'}
          </button>
          <button
            type="button"
            onClick={() => onOpenModal('transfer')}
            className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-4 py-2 text-sm font-semibold text-text transition hover:bg-surface-elevated"
          >
            <ArrowLeftRight className="h-4 w-4 text-muted" />
            Transfer
          </button>
          <button
            type="button"
            onClick={() => onOpenModal('masuk')}
            className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-4 py-2 text-sm font-semibold text-income transition hover:bg-surface-elevated"
          >
            <ArrowDown className="h-4 w-4" />
            Pemasukan
          </button>
          <button
            type="button"
            onClick={() => onOpenModal('keluar')}
            className="inline-flex items-center gap-1.5 rounded-full bg-accent px-4 py-2 text-sm font-bold text-accent-text transition hover:bg-accent-hover"
          >
            <ArrowUp className="h-4 w-4 stroke-[2.5]" />
            Pengeluaran
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      {/* Grid Utama: Kiri (Saldo + Chart + Donut) & Kanan (Transaksi Terakhir + Target Tabungan) */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="space-y-5 xl:col-span-8">
          {/* Kartu Hero: Total Saldo (terpisah dari filter periode) */}
          <div className="hero-card relative overflow-hidden rounded-2xl p-5 md:p-6">
            <div className="pointer-events-none absolute -right-10 -top-10 h-44 w-44 rounded-full border-[18px] border-accent/15" />
            <div className="relative flex items-start justify-between gap-4">
              <div>
                <p className="hero-card-muted text-xs font-semibold uppercase tracking-wider">
                  Saldo saat ini — total semua dompet
                </p>
                <div className="mt-1.5 text-3xl font-extrabold tabular-nums tracking-tight md:text-4xl">
                  {loading && !summary
                    ? 'Memuat...'
                    : formatRupiah(summary?.total_balance ?? 0, privacyMode)}
                </div>
                <p className="hero-card-muted mt-1 text-xs">
                  Tidak terpengaruh filter periode • Dihitung dari saldo awal + seluruh transaksi aktif
                </p>
              </div>
              <button
                type="button"
                onClick={togglePrivacy}
                className="hidden rounded-full border border-white/15 bg-white/5 p-2 text-white/80 hover:bg-white/10 md:inline-flex"
                title={privacyMode ? 'Tampilkan saldo' : 'Sembunyikan saldo'}
              >
                {privacyMode ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {/* Kartu Terpisah: Ringkasan Periode */}
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
            <div className="card-surface card-surface-interactive rounded-2xl p-4">
              <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
                <span className="inline-flex h-5 w-5 items-center justify-center rounded-md bg-income/15 text-income">
                  <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                Pemasukan periode
              </div>
              <div className="mt-2 text-xl font-extrabold tabular-nums text-income">
                {loading && !summary ? (
                  <span className="skeleton inline-block h-7 w-28" />
                ) : (
                  formatRupiah(summary?.income.current ?? 0, privacyMode)
                )}
              </div>
              <div className="mt-1">
                <ChangeBadge value={summary?.income.change_percent ?? null} />
              </div>
            </div>

            <div className="card-surface card-surface-interactive rounded-2xl p-4">
              <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
                <span className="inline-flex h-5 w-5 items-center justify-center rounded-md bg-expense/15 text-expense">
                  <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                Pengeluaran periode
              </div>
              <div className="mt-2 text-xl font-extrabold tabular-nums text-expense">
                {loading && !summary ? (
                  <span className="skeleton inline-block h-7 w-28" />
                ) : (
                  formatRupiah(summary?.expense.current ?? 0, privacyMode)
                )}
              </div>
              <div className="mt-1">
                <ChangeBadge value={summary?.expense.change_percent ?? null} invert />
              </div>
            </div>

            <div className="card-surface card-surface-interactive rounded-2xl p-4">
              <div className="flex items-center gap-1.5 text-xs font-medium text-muted">
                <span
                  className={`inline-flex h-5 w-5 items-center justify-center rounded-md ${
                    netPositive ? 'bg-income/15 text-income' : 'bg-danger/15 text-danger'
                  }`}
                >
                  {netPositive ? (
                    <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    <TrendingDown className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                </span>
                Selisih periode ini
              </div>
              <div
                className={`mt-2 text-xl font-extrabold tabular-nums ${
                  netPositive ? 'text-income' : 'text-danger'
                }`}
              >
                {loading && !summary ? (
                  <span className="skeleton inline-block h-7 w-28" />
                ) : (
                  formatRupiah(summary?.net.current ?? 0, privacyMode)
                )}
              </div>
              <div className="mt-1">
                <ChangeBadge value={summary?.net.change_percent ?? null} />
              </div>
            </div>
          </div>

          {/* Baris Filter */}
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex rounded-full border border-border bg-surface p-1">
              {GRANULARITY_TABS.map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setGranularity(tab.key)}
                  className={`rounded-full px-3.5 py-1 text-xs font-semibold transition ${
                    granularity === tab.key
                      ? 'bg-surface-elevated text-text shadow-sm'
                      : 'text-muted hover:text-text'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2 py-1 text-xs font-semibold">
              <button
                type="button"
                onClick={() => setAnchorISO((a) => shiftAnchor(granularity, a, -1))}
                className="rounded-full p-1 text-muted hover:bg-surface-elevated hover:text-text"
                aria-label="Periode sebelumnya"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <span className="min-w-[118px] text-center">{range.label}</span>
              <button
                type="button"
                onClick={() => setAnchorISO((a) => shiftAnchor(granularity, a, 1))}
                className="rounded-full p-1 text-muted hover:bg-surface-elevated hover:text-text"
                aria-label="Periode berikutnya"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>

            <select
              value={selectedWalletId}
              onChange={(e) => setSelectedWalletId(e.target.value)}
              className="rounded-full border border-border bg-surface px-3.5 py-1.5 text-xs font-semibold text-text outline-none focus:border-accent"
            >
              <option value="">Semua dompet</option>
              {wallets.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
          </div>

          {/* Insight Otomatis & Proyeksi Akhir Bulan */}
          {insights && (
            <div className="card-surface rounded-2xl p-4">
              <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                <div className="space-y-1.5">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-accent">
                    <Lightbulb className="h-3.5 w-3.5" />
                    Insight Otomatis
                  </div>
                  {insights.insights.length === 0 ? (
                    <p className="text-xs text-muted">
                      Belum cukup data untuk membuat insight pada periode ini.
                    </p>
                  ) : (
                    insights.insights.map((ins, idx) => (
                      <p key={idx} className="text-sm text-text">
                        • {ins.message}
                      </p>
                    ))
                  )}
                </div>
                <div className="shrink-0 rounded-xl border border-border bg-surface-elevated px-3.5 py-2.5 text-left md:text-right">
                  <div className="text-[11px] font-medium text-muted">
                    Proyeksi sisa saldo akhir bulan
                  </div>
                  <div className="mt-0.5 text-base font-extrabold tabular-nums text-text">
                    {formatRupiah(insights.projection.projected_end_balance, privacyMode)}
                  </div>
                  <div className="text-[11px] text-muted">
                    Rata-rata {formatRupiah(insights.projection.avg_daily_expense, privacyMode)}/hari
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Grafik Arus Uang + Donut Per Kategori */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            {/* Arus Uang */}
            <div className="card-surface rounded-2xl p-5 lg:col-span-7">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold">Arus uang</h2>
                  <p className="text-xs text-muted">
                    {useLineChart
                      ? 'Grafik garis + saldo kumulatif (rentang > 14 hari)'
                      : 'Pemasukan vs pengeluaran harian'}
                  </p>
                </div>
                <div className="flex items-center gap-3 text-xs text-muted">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm bg-income" /> Pemasukan
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-sm bg-expense" /> Pengeluaran
                  </span>
                </div>
              </div>

              <div className="h-60 w-full">
                {chartData.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-sm text-muted">
                    Belum ada data arus uang pada periode ini.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    {useLineChart ? (
                      <ComposedChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="shortLabel" tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                        <YAxis tickFormatter={(v) => formatCompactRupiah(v, privacyMode)} tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'var(--surface-elevated)',
                            border: '1px solid var(--border)',
                            borderRadius: '12px',
                            color: 'var(--text)',
                            fontSize: '12px',
                          }}
                          formatter={(val: number) => formatRupiah(val, privacyMode)}
                        />
                        <Bar dataKey="income" name="Pemasukan" fill="var(--income)" radius={[4, 4, 0, 0]} maxBarSize={20} />
                        <Bar dataKey="expense" name="Pengeluaran" fill="var(--expense)" radius={[4, 4, 0, 0]} maxBarSize={20} />
                        <Line type="monotone" dataKey="cumulative_balance" name="Saldo kumulatif" stroke="var(--accent)" strokeWidth={2.5} dot={false} />
                      </ComposedChart>
                    ) : (
                      <BarChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="shortLabel" tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                        <YAxis tickFormatter={(v) => formatCompactRupiah(v, privacyMode)} tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'var(--surface-elevated)',
                            border: '1px solid var(--border)',
                            borderRadius: '12px',
                            color: 'var(--text)',
                            fontSize: '12px',
                          }}
                          formatter={(val: number) => formatRupiah(val, privacyMode)}
                        />
                        <Bar dataKey="income" name="Pemasukan" fill="var(--income)" radius={[4, 4, 0, 0]} maxBarSize={18} />
                        <Bar dataKey="expense" name="Pengeluaran" fill="var(--expense)" radius={[4, 4, 0, 0]} maxBarSize={18} />
                      </BarChart>
                    )}
                  </ResponsiveContainer>
                )}
              </div>

              <div className="mt-3 border-t border-border pt-3">
                <button
                  type="button"
                  onClick={() => setShowTable((s) => !s)}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-text"
                >
                  <Table2 className="h-3.5 w-3.5" />
                  {showTable ? 'Sembunyikan tabel' : 'Tampilkan tabel'}
                </button>

                {showTable && chartData.length > 0 && (
                  <div className="mt-2 max-h-44 overflow-y-auto">
                    <table className="w-full text-xs">
                      <thead>
                        <tr className="border-b border-border text-left text-muted">
                          <th className="py-1.5 font-medium">Periode</th>
                          <th className="py-1.5 text-right font-medium">Pemasukan</th>
                          <th className="py-1.5 text-right font-medium">Pengeluaran</th>
                        </tr>
                      </thead>
                      <tbody>
                        {[...chartData].reverse().map((row) => (
                          <tr key={row.label} className="border-b border-border/50 last:border-0">
                            <td className="py-1.5 text-muted">{row.shortLabel}</td>
                            <td className="py-1.5 text-right tabular-nums text-income">
                              {formatRupiah(row.income, privacyMode)}
                            </td>
                            <td className="py-1.5 text-right tabular-nums text-expense">
                              {formatRupiah(row.expense, privacyMode)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>

            {/* Donut Per Kategori */}
            <div className="card-surface rounded-2xl p-5 lg:col-span-5">
              <div className="mb-3 flex items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold">Per kategori</h2>
                  <p className="text-xs text-muted">{range.label}</p>
                </div>
                <div className="inline-flex rounded-full border border-border bg-surface-elevated p-0.5 text-xs">
                  {(['keluar', 'masuk'] as CategoryType[]).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => {
                        setCategoryTab(t)
                        setSelectedCategoryId(null)
                      }}
                      className={`rounded-full px-3 py-1 font-semibold capitalize transition ${
                        categoryTab === t
                          ? 'bg-surface text-text shadow-sm'
                          : 'text-muted hover:text-text'
                      }`}
                    >
                      {t === 'keluar' ? 'Keluar' : 'Masuk'}
                    </button>
                  ))}
                </div>
              </div>

              {breakdown && breakdown.items.length > 0 ? (
                <>
                  <div className="relative h-48 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={breakdown.items}
                          dataKey="amount"
                          nameKey="category_name"
                          innerRadius={56}
                          outerRadius={80}
                          paddingAngle={2}
                          onClick={(entry) => {
                            const cid = entry.category_id ?? null
                            setSelectedCategoryId((prev) => (prev === cid ? null : cid))
                          }}
                        >
                          {breakdown.items.map((item) => (
                            <Cell
                              key={`${item.category_id}-${item.category_name}`}
                              fill={item.category_color || '#64748b'}
                              cursor="pointer"
                              opacity={
                                selectedCategoryId === null || selectedCategoryId === item.category_id
                                  ? 1
                                  : 0.35
                              }
                            />
                          ))}
                        </Pie>
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'var(--surface-elevated)',
                            border: '1px solid var(--border)',
                            borderRadius: '12px',
                            color: 'var(--text)',
                            fontSize: '12px',
                          }}
                          formatter={(val: number) => formatRupiah(val, privacyMode)}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                      <span className="text-[11px] text-muted">
                        Total {categoryTab === 'keluar' ? 'keluar' : 'masuk'}
                      </span>
                      <span className="text-base font-extrabold tabular-nums">
                        {formatCompactRupiah(breakdown.total, privacyMode)}
                      </span>
                    </div>
                  </div>

                  <div className="mt-2 space-y-1.5">
                    {breakdown.items.slice(0, 6).map((item) => {
                      const active = selectedCategoryId === item.category_id
                      const pctDiff = item.change_percent
                      return (
                        <button
                          key={`${item.category_id}-${item.category_name}`}
                          type="button"
                          onClick={() =>
                            setSelectedCategoryId((prev) =>
                              prev === item.category_id ? null : item.category_id,
                            )
                          }
                          className={`flex w-full items-center justify-between rounded-xl px-2.5 py-1.5 text-left text-xs transition ${
                            active
                              ? 'bg-accent/15 ring-1 ring-accent/40'
                              : 'hover:bg-surface-elevated'
                          }`}
                        >
                          <div className="flex min-w-0 items-center gap-2">
                            <span
                              className="h-2.5 w-2.5 shrink-0 rounded-full"
                              style={{ backgroundColor: item.category_color || '#64748b' }}
                            />
                            <span className="truncate font-medium">{item.category_name}</span>
                            <span className="text-muted">{item.percent.toFixed(0)}%</span>
                          </div>
                          <div className="text-right">
                            <div className="font-bold tabular-nums">
                              {formatRupiah(item.amount, privacyMode)}
                            </div>
                            {pctDiff !== null && item.previous_amount > 0 && (
                              <div className="text-[10px] text-muted">
                                {pctDiff >= 0 ? `naik ${pctDiff.toFixed(0)}%` : `turun ${Math.abs(pctDiff).toFixed(0)}%`}
                              </div>
                            )}
                          </div>
                        </button>
                      )
                    })}
                  </div>
                </>
              ) : (
                <div className="flex h-52 items-center justify-center text-sm text-muted">
                  Belum ada data {categoryTab === 'keluar' ? 'pengeluaran' : 'pemasukan'}.
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Kolom Kanan: Transaksi Terakhir + Target Tabungan */}
        <div className="space-y-5 xl:col-span-4">
          <div className="card-surface rounded-2xl p-5">
            <div className="mb-3 flex items-center justify-between">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
                  {selectedCategoryId !== null ? 'Tersaring kategori' : 'Aktivitas terbaru'}
                </p>
                <h2 className="text-base font-bold">Transaksi terakhir</h2>
              </div>
              {selectedCategoryId !== null && (
                <button
                  type="button"
                  onClick={() => setSelectedCategoryId(null)}
                  className="rounded-full bg-surface-elevated px-2.5 py-1 text-[11px] font-semibold text-accent hover:opacity-80"
                >
                  Hapus filter
                </button>
              )}
            </div>

            {recent && recent.items.length > 0 ? (
              <div className="space-y-2.5">
                {recent.items.map((tx) => {
                  const initial = (tx.note || tx.category_name || 'T').slice(0, 1).toUpperCase()
                  const isTransfer = tx.type === 'transfer'
                  const color = isTransfer ? '#64748b' : tx.category_color || '#38bdf8'
                  return (
                    <div
                      key={tx.id}
                      className="flex items-center justify-between gap-3 rounded-xl px-1.5 py-1.5 hover:bg-surface-elevated"
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <div
                          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-sm font-bold text-white"
                          style={{ backgroundColor: color }}
                        >
                          {isTransfer ? <ArrowLeftRight className="h-4 w-4" /> : initial}
                        </div>
                        <div className="min-w-0">
                          <div className="truncate text-sm font-semibold">
                            {tx.note || tx.category_name || (isTransfer ? 'Transfer' : 'Transaksi')}
                          </div>
                          <div className="truncate text-[11px] text-muted">
                            {isTransfer
                              ? `${tx.wallet_name} → ${tx.to_wallet_name}`
                              : `${tx.category_name || 'Tanpa kategori'} · ${tx.wallet_name || '-'}`}{' '}
                            · {formatRelativeDate(tx.date)}
                          </div>
                        </div>
                      </div>
                      <div
                        className={`shrink-0 text-sm font-bold tabular-nums ${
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
                  )
                })}
              </div>
            ) : (
              <div className="py-8 text-center text-sm text-muted">
                Belum ada transaksi tercatat.
              </div>
            )}

            <div className="mt-4 flex items-center justify-between border-t border-border pt-3 text-xs">
              <span className="text-muted">{recent?.total ?? 0} item</span>
              <Link to="/riwayat" className="font-semibold text-accent hover:underline">
                Lihat semua →
              </Link>
            </div>
          </div>

          {/* Target Tabungan */}
          <div className="card-surface rounded-2xl p-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-bold">Target tabungan</h2>
              <Link to="/target" className="text-xs font-semibold text-muted hover:text-text">
                Semua
              </Link>
            </div>

            {goals.length > 0 ? (
              <div className="space-y-3.5">
                {goals.slice(0, 4).map((g) => (
                  <div key={g.id} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold">{g.name}</span>
                      <span className="font-bold text-muted">{g.percent.toFixed(0)}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-surface-elevated">
                      <div
                        className="h-full rounded-full transition-all"
                        style={{
                          width: `${Math.min(g.percent, 100)}%`,
                          backgroundColor: g.color || 'var(--income)',
                        }}
                      />
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-muted tabular-nums">
                      <span>{formatRupiah(g.current_amount, privacyMode)}</span>
                      <span>dari {formatRupiah(g.target_amount, privacyMode)}</span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-6 text-center text-xs text-muted">
                Belum ada target tabungan. Tambah di menu Target tabungan.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
