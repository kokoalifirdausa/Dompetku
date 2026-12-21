export type WalletType = 'tunai' | 'bank' | 'e-wallet'
export type CategoryType = 'masuk' | 'keluar'
export type TransactionType = 'masuk' | 'keluar' | 'transfer'
export type Granularity = 'harian' | 'mingguan' | 'bulanan' | 'tahunan'

export interface Wallet {
  id: number
  name: string
  type: WalletType
  initial_balance: number
  balance: number
  color: string
  icon: string
  is_archived: boolean
}

export interface Category {
  id: number
  name: string
  type: CategoryType
  color: string
  icon: string
  is_default: boolean
}

export interface Transaction {
  id: number
  date: string
  type: TransactionType
  amount: number
  wallet_id: number
  wallet_name: string | null
  to_wallet_id: number | null
  to_wallet_name: string | null
  category_id: number | null
  category_name: string | null
  category_color: string | null
  note: string
  source: string
  attachment_path: string | null
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export interface TransactionListResponse {
  items: Transaction[]
  total: number
  limit: number
  offset: number
}

export interface SavingsGoal {
  id: number
  name: string
  target_amount: number
  current_amount: number
  deadline: string | null
  color: string
  icon: string
  percent: number
}

export interface PeriodMetric {
  current: number
  previous: number
  diff: number
  change_percent: number | null
}

export interface SummaryResponse {
  start_date: string
  end_date: string
  previous_start_date: string
  previous_end_date: string
  wallet_id: number | null
  total_balance: number
  income: PeriodMetric
  expense: PeriodMetric
  net: PeriodMetric
}

export interface CashflowPoint {
  label: string
  start_date: string
  end_date: string
  income: number
  expense: number
  net: number
  cumulative_balance: number
}

export interface CashflowResponse {
  start_date: string
  end_date: string
  granularity: Granularity
  wallet_id: number | null
  points: CashflowPoint[]
}

export interface CategoryBreakdownItem {
  category_id: number | null
  category_name: string
  category_color: string
  amount: number
  percent: number
  previous_amount: number
  change_percent: number | null
}

export interface CategoryBreakdownResponse {
  start_date: string
  end_date: string
  type: CategoryType
  wallet_id: number | null
  total: number
  items: CategoryBreakdownItem[]
}

export interface InsightItem {
  kind: 'up' | 'down' | 'info'
  message: string
}

export interface ProjectionInfo {
  days_elapsed: number
  days_remaining: number
  days_in_month: number
  avg_daily_expense: number
  spent_this_month: number
  projected_month_expense: number
  current_balance: number
  projected_end_balance: number
}

export interface InsightsResponse {
  insights: InsightItem[]
  projection: ProjectionInfo
}
