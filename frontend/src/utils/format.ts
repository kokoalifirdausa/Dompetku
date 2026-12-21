import type { Granularity } from '../types'

const JAKARTA_TZ = 'Asia/Jakarta'

export function formatRupiah(amount: number, masked = false): string {
  if (masked) return 'Rp •••'
  const sign = amount < 0 ? '-' : ''
  const abs = Math.abs(Math.round(amount))
  return `${sign}Rp ${abs.toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')}`
}

export function formatCompactRupiah(amount: number, masked = false): string {
  if (masked) return '•••'
  const abs = Math.abs(amount)
  if (abs >= 1_000_000) {
    const val = (abs / 1_000_000).toFixed(abs % 1_000_000 === 0 ? 0 : 1).replace('.', ',')
    return `${amount < 0 ? '-' : ''}${val} jt`
  }
  if (abs >= 1_000) {
    return `${amount < 0 ? '-' : ''}${Math.round(abs / 1_000)} rb`
  }
  return `${amount}`
}

export function getGreeting(): string {
  const hourStr = new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    hour12: false,
    timeZone: JAKARTA_TZ,
  }).format(new Date())
  const hour = Number(hourStr)
  if (hour >= 4 && hour < 11) return 'Selamat pagi'
  if (hour >= 11 && hour < 15) return 'Selamat siang'
  if (hour >= 15 && hour < 18) return 'Selamat sore'
  return 'Selamat malam'
}

export function todayJakartaISO(): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: JAKARTA_TZ,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
}

export function addDaysISO(iso: string, delta: number): string {
  const [y, m, d] = iso.split('-').map(Number)
  const dt = new Date(Date.UTC(y, m - 1, d + delta))
  return dt.toISOString().slice(0, 10)
}

export function diffDaysInclusive(startISO: string, endISO: string): number {
  const [y1, m1, d1] = startISO.split('-').map(Number)
  const [y2, m2, d2] = endISO.split('-').map(Number)
  const ms = Date.UTC(y2, m2 - 1, d2) - Date.UTC(y1, m1 - 1, d1)
  return Math.floor(ms / 86_400_000) + 1
}

export function formatShortDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
  return `${d} ${months[(m - 1) % 12]}`
}

export function formatRelativeDate(iso: string): string {
  const today = todayJakartaISO()
  if (iso === today) return 'Hari ini'
  if (iso === addDaysISO(today, -1)) return 'Kemarin'
  return formatShortDate(iso)
}

export function getRangeForGranularity(
  granularity: Granularity,
  anchorISO: string,
): { start: string; end: string; label: string } {
  const [y, m] = anchorISO.split('-').map(Number)
  if (granularity === 'harian') {
    const start = addDaysISO(anchorISO, -13)
    const end = anchorISO
    return { start, end, label: `${formatShortDate(start)} – ${formatShortDate(end)}` }
  }
  if (granularity === 'mingguan') {
    const start = addDaysISO(anchorISO, -27)
    const end = anchorISO
    return { start, end, label: `${formatShortDate(start)} – ${formatShortDate(end)}` }
  }
  if (granularity === 'bulanan') {
    const start = `${y}-${String(m).padStart(2, '0')}-01`
    const lastDay = new Date(Date.UTC(y, m, 0)).getUTCDate()
    const end = `${y}-${String(m).padStart(2, '0')}-${String(lastDay).padStart(2, '0')}`
    const monthNames = [
      'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
      'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember',
    ]
    return { start, end, label: `${monthNames[m - 1]} ${y}` }
  }
  return { start: `${y}-01-01`, end: `${y}-12-31`, label: `Tahun ${y}` }
}

export function shiftAnchor(granularity: Granularity, anchorISO: string, direction: -1 | 1): string {
  const [y, m, d] = anchorISO.split('-').map(Number)
  if (granularity === 'harian') return addDaysISO(anchorISO, direction * 14)
  if (granularity === 'mingguan') return addDaysISO(anchorISO, direction * 28)
  if (granularity === 'bulanan') {
    const dt = new Date(Date.UTC(y, m - 1 + direction, 1))
    return dt.toISOString().slice(0, 10)
  }
  return `${y + direction}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`
}
