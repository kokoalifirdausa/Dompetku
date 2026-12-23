import { NavLink, Outlet } from 'react-router-dom'
import {
  ArrowLeftRight,
  BarChart3,
  CalendarDays,
  Eye,
  EyeOff,
  FileUp,
  Home,
  LogOut,
  Moon,
  PieChart,
  Plus,
  Repeat,
  Sun,
  Tag,
  Target,
  Wallet,
} from 'lucide-react'
import { useApp } from '../context/AppContext'

const NAV_GROUPS = [
  {
    label: 'UTAMA',
    items: [
      { to: '/', label: 'Ringkasan', icon: Home, end: true },
      { to: '/riwayat', label: 'Riwayat transaksi', icon: ArrowLeftRight },
      { to: '/dompet', label: 'Dompet', icon: Wallet },
    ],
  },
  {
    label: 'PERENCANAAN',
    items: [
      { to: '/kalender', label: 'Kalender tagihan', icon: CalendarDays },
      { to: '/anggaran', label: 'Anggaran', icon: PieChart },
      { to: '/target', label: 'Target tabungan', icon: Target },
      { to: '/rutin', label: 'Rutin & rencana', icon: Repeat },
    ],
  },
  {
    label: 'DATA',
    items: [
      { to: '/impor', label: 'Impor mutasi', icon: FileUp },
      { to: '/kategori', label: 'Kategori', icon: Tag },
      { to: '/laporan', label: 'Laporan bulanan', icon: BarChart3 },
    ],
  },
]

const MOBILE_ITEMS = [
  { to: '/', label: 'Ringkasan', icon: Home, end: true },
  { to: '/kalender', label: 'Kalender', icon: CalendarDays },
  { to: '/riwayat', label: 'Riwayat', icon: ArrowLeftRight },
  { to: '/dompet', label: 'Dompet', icon: Wallet },
  { to: '/laporan', label: 'Laporan', icon: BarChart3 },
]

interface LayoutProps {
  onQuickAdd: () => void
}

export function Layout({ onQuickAdd }: LayoutProps) {
  const { privacyMode, togglePrivacy, theme, toggleTheme, logout } = useApp()

  return (
    <div className="min-h-screen bg-bg text-text md:flex">
      {/* Sidebar Desktop */}
      <aside
        className="hidden w-64 shrink-0 flex-col border-r border-border backdrop-blur-xl md:sticky md:top-0 md:flex md:h-screen"
        style={{ backgroundColor: 'var(--sidebar-bg)' }}
      >
        <div className="flex items-center gap-3 px-5 py-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-accent text-base font-extrabold text-accent-text shadow-[0_0_24px_rgba(99,102,241,0.45)]">
            R
          </div>
          <div>
            <div className="text-lg font-extrabold leading-none tracking-tight">Receh</div>
            <div className="mt-1 text-[11px] font-medium text-muted">Keuangan Pribadi</div>
          </div>
        </div>

        <div className="px-4 pb-5">
          <button
            type="button"
            onClick={onQuickAdd}
            className="flex w-full cursor-pointer items-center justify-center gap-2 rounded-full bg-accent px-4 py-2.5 text-sm font-bold text-accent-text shadow-[0_8px_20px_-8px_rgba(99,102,241,0.75)] transition-all duration-200 hover:bg-accent-hover hover:shadow-[0_10px_24px_-8px_rgba(99,102,241,0.9)] active:scale-[0.98]"
          >
            <Plus className="h-4 w-4 stroke-[2.5]" aria-hidden="true" />
            Catat transaksi
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 pb-4" aria-label="Menu utama">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-muted/85">
                {group.label}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) =>
                        `relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150 ${
                          isActive
                            ? 'bg-accent/15 text-accent font-semibold shadow-[inset_0_0_0_1px_rgba(99,102,241,0.32)]'
                            : 'text-muted hover:bg-surface-elevated hover:text-text'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          {isActive && (
                            <span
                              className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-accent"
                              aria-hidden="true"
                            />
                          )}
                          <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>{item.label}</span>
                        </>
                      )}
                    </NavLink>
                  )
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-border p-3 space-y-1">
          <div className="grid grid-cols-2 gap-1.5 pb-1">
            <button
              type="button"
              onClick={togglePrivacy}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-border px-2 py-1.5 text-xs font-medium text-muted hover:bg-surface-elevated hover:text-text"
              title="Mode privasi saldo"
            >
              {privacyMode ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
              {privacyMode ? 'Tampilkan' : 'Sembunyikan'}
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-border px-2 py-1.5 text-xs font-medium text-muted hover:bg-surface-elevated hover:text-text"
              title="Ganti tema"
            >
              {theme === 'dark' ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              {theme === 'dark' ? 'Terang' : 'Gelap'}
            </button>
          </div>
          <button
            type="button"
            onClick={logout}
            className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium text-muted hover:bg-danger/10 hover:text-danger"
          >
            <LogOut className="h-4 w-4" />
            <span>Keluar</span>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="min-w-0 flex-1 px-4 pb-24 pt-4 md:px-7 md:pb-8 md:pt-6">
        <Outlet />
      </main>

      {/* Navigasi Bawah Mobile */}
      <nav
        className="fixed bottom-0 left-0 right-0 z-40 flex items-center justify-around border-t border-border px-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-2 backdrop-blur-xl md:hidden"
        style={{ backgroundColor: 'var(--sidebar-bg)' }}
        aria-label="Navigasi bawah"
      >
        {MOBILE_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex min-h-[44px] min-w-[56px] flex-col items-center justify-center gap-0.5 rounded-xl px-2 py-1 text-[11px] font-medium transition-colors ${
                  isActive ? 'bg-accent/12 text-accent font-semibold' : 'text-muted'
                }`
              }
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          )
        })}
      </nav>
    </div>
  )
}
