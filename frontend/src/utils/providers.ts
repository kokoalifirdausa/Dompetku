import type { WalletType } from '../types'

export type ProviderGroup = 'bank' | 'e-wallet' | 'e-money' | 'tunai'

export interface ProviderPreset {
  id: string
  name: string
  shortLabel: string
  group: ProviderGroup
  walletType: WalletType
  color: string
  textColor?: string
}

export const PROVIDER_PRESETS: ProviderPreset[] = [
  // Bank
  { id: 'bca', name: 'BCA', shortLabel: 'BCA', group: 'bank', walletType: 'bank', color: '#005baa' },
  { id: 'mandiri', name: 'Mandiri', shortLabel: 'MDR', group: 'bank', walletType: 'bank', color: '#003d79' },
  { id: 'bri', name: 'BRI', shortLabel: 'BRI', group: 'bank', walletType: 'bank', color: '#00529c' },
  { id: 'bni', name: 'BNI', shortLabel: 'BNI', group: 'bank', walletType: 'bank', color: '#006677' },
  { id: 'bsi', name: 'BSI', shortLabel: 'BSI', group: 'bank', walletType: 'bank', color: '#00a39d' },
  { id: 'btn', name: 'BTN', shortLabel: 'BTN', group: 'bank', walletType: 'bank', color: '#003f87' },
  { id: 'cimb', name: 'CIMB Niaga', shortLabel: 'CIMB', group: 'bank', walletType: 'bank', color: '#7b0000' },
  { id: 'permata', name: 'Permata', shortLabel: 'PMT', group: 'bank', walletType: 'bank', color: '#00884a' },
  { id: 'danamon', name: 'Danamon', shortLabel: 'DNM', group: 'bank', walletType: 'bank', color: '#f37021' },
  { id: 'ocbc', name: 'OCBC', shortLabel: 'OCBC', group: 'bank', walletType: 'bank', color: '#ed1c24' },
  { id: 'maybank', name: 'Maybank', shortLabel: 'MBB', group: 'bank', walletType: 'bank', color: '#f5b800', textColor: '#111827' },
  { id: 'panin', name: 'Panin Bank', shortLabel: 'PAN', group: 'bank', walletType: 'bank', color: '#0b4f8c' },
  { id: 'seabank', name: 'SeaBank', shortLabel: 'SEA', group: 'bank', walletType: 'bank', color: '#f97316' },
  { id: 'jago', name: 'Bank Jago', shortLabel: 'JAGO', group: 'bank', walletType: 'bank', color: '#7c3aed' },
  { id: 'blu', name: 'blu by BCA', shortLabel: 'blu', group: 'bank', walletType: 'bank', color: '#0ea5e9' },
  { id: 'jenius', name: 'Jenius', shortLabel: 'JNS', group: 'bank', walletType: 'bank', color: '#00a9e0' },
  { id: 'neo', name: 'Neo Commerce', shortLabel: 'NEO', group: 'bank', walletType: 'bank', color: '#eab308', textColor: '#111827' },

  // E-wallet
  { id: 'gopay', name: 'GoPay', shortLabel: 'GP', group: 'e-wallet', walletType: 'e-wallet', color: '#00aed6' },
  { id: 'ovo', name: 'OVO', shortLabel: 'OVO', group: 'e-wallet', walletType: 'e-wallet', color: '#4c3494' },
  { id: 'dana', name: 'DANA', shortLabel: 'DANA', group: 'e-wallet', walletType: 'e-wallet', color: '#118eea' },
  { id: 'shopeepay', name: 'ShopeePay', shortLabel: 'SPay', group: 'e-wallet', walletType: 'e-wallet', color: '#ee4d2d' },
  { id: 'linkaja', name: 'LinkAja', shortLabel: 'LA', group: 'e-wallet', walletType: 'e-wallet', color: '#e1251b' },
  { id: 'isaku', name: 'i.Saku', shortLabel: 'iSK', group: 'e-wallet', walletType: 'e-wallet', color: '#0284c7' },

  // E-money
  { id: 'flazz', name: 'Flazz BCA', shortLabel: 'Flazz', group: 'e-money', walletType: 'e-wallet', color: '#0284c7' },
  { id: 'emoney', name: 'e-Money Mandiri', shortLabel: 'e-Mny', group: 'e-money', walletType: 'e-wallet', color: '#1d4ed8' },
  { id: 'brizzi', name: 'Brizzi BRI', shortLabel: 'BRZ', group: 'e-money', walletType: 'e-wallet', color: '#0369a1' },
  { id: 'tapcash', name: 'TapCash BNI', shortLabel: 'Tap', group: 'e-money', walletType: 'e-wallet', color: '#0f766e' },
  { id: 'jakcard', name: 'JakCard', shortLabel: 'JAK', group: 'e-money', walletType: 'e-wallet', color: '#dc2626' },

  // Tunai
  { id: 'tunai', name: 'Tunai', shortLabel: 'Rp', group: 'tunai', walletType: 'tunai', color: '#16a34a' },
  { id: 'kaskecil', name: 'Kas Kecil', shortLabel: 'KAS', group: 'tunai', walletType: 'tunai', color: '#059669' },
]

export const QUICK_ADD_IDS = ['mandiri', 'bri', 'bni', 'bsi', 'gopay', 'ovo', 'dana', 'shopeepay', 'flazz']

export function findProviderForWalletName(name: string): ProviderPreset | undefined {
  const low = name.trim().toLowerCase()
  return PROVIDER_PRESETS.find(
    (p) => low === p.name.toLowerCase() || low.includes(p.id),
  )
}
