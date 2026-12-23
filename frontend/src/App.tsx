import { useCallback, useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { apiFetch } from './api/client'
import { Layout } from './components/Layout'
import { TransactionModal } from './components/TransactionModal'
import { AppProvider, useApp } from './context/AppContext'
import { AnggaranPage } from './pages/AnggaranPage'
import { DashboardPage } from './pages/DashboardPage'
import { DompetPage } from './pages/DompetPage'
import { ImporPage } from './pages/ImporPage'
import { KalenderPage } from './pages/KalenderPage'
import { KategoriPage } from './pages/KategoriPage'
import { LaporanPage } from './pages/LaporanPage'
import { LoginPage } from './pages/LoginPage'
import { RiwayatPage } from './pages/RiwayatPage'
import { RutinPage } from './pages/RutinPage'
import { TargetPage } from './pages/TargetPage'
import type { Category, Transaction, TransactionType, Wallet } from './types'

function AuthenticatedApp() {
  const { authenticated, authChecked } = useApp()
  const [wallets, setWallets] = useState<Wallet[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [refreshKey, setRefreshKey] = useState(0)
  const [modalOpen, setModalOpen] = useState(false)
  const [modalType, setModalType] = useState<TransactionType>('keluar')
  const [editingTx, setEditingTx] = useState<Transaction | null>(null)

  const loadMeta = useCallback(async () => {
    try {
      const [wRes, cRes] = await Promise.all([
        apiFetch<Wallet[]>('/api/wallets'),
        apiFetch<Category[]>('/api/categories'),
      ])
      setWallets(wRes)
      setCategories(cRes)
    } catch {
      // ditangani handler 401 global
    }
  }, [])

  useEffect(() => {
    if (authenticated) {
      loadMeta()
    }
  }, [authenticated, refreshKey, loadMeta])

  const openModal = (type: TransactionType) => {
    setEditingTx(null)
    setModalType(type)
    setModalOpen(true)
  }

  const openEditModal = (tx: Transaction) => {
    setEditingTx(tx)
    setModalType(tx.type)
    setModalOpen(true)
  }

  if (!authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg text-sm text-muted">
        Memuat Receh...
      </div>
    )
  }

  if (!authenticated) {
    return <LoginPage />
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout onQuickAdd={() => openModal('keluar')} />}>
          <Route
            path="/"
            element={
              <DashboardPage
                wallets={wallets}
                refreshKey={refreshKey}
                onOpenModal={openModal}
              />
            }
          />
          <Route
            path="/riwayat"
            element={
              <RiwayatPage
                wallets={wallets}
                categories={categories}
                refreshKey={refreshKey}
                onEdit={openEditModal}
                onChanged={() => setRefreshKey((k) => k + 1)}
              />
            }
          />
          <Route
            path="/dompet"
            element={
              <DompetPage
                wallets={wallets}
                onChanged={() => setRefreshKey((k) => k + 1)}
              />
            }
          />
          <Route
            path="/kalender"
            element={
              <KalenderPage
                refreshKey={refreshKey}
                onChanged={() => setRefreshKey((k) => k + 1)}
              />
            }
          />
          <Route
            path="/anggaran"
            element={<AnggaranPage categories={categories} refreshKey={refreshKey} />}
          />
          <Route
            path="/target"
            element={<TargetPage onChanged={() => setRefreshKey((k) => k + 1)} />}
          />
          <Route
            path="/rutin"
            element={<RutinPage wallets={wallets} categories={categories} />}
          />
          <Route
            path="/impor"
            element={
              <ImporPage
                wallets={wallets}
                categories={categories}
                onChanged={() => setRefreshKey((k) => k + 1)}
              />
            }
          />
          <Route
            path="/kategori"
            element={
              <KategoriPage
                categories={categories}
                onChanged={() => setRefreshKey((k) => k + 1)}
              />
            }
          />
          <Route
            path="/laporan"
            element={<LaporanPage refreshKey={refreshKey} />}
          />
        </Route>
      </Routes>

      <TransactionModal
        open={modalOpen}
        initialType={modalType}
        editingTx={editingTx}
        wallets={wallets}
        categories={categories}
        onClose={() => {
          setModalOpen(false)
          setEditingTx(null)
        }}
        onSaved={() => setRefreshKey((k) => k + 1)}
      />
    </BrowserRouter>
  )
}

export default function App() {
  return (
    <AppProvider>
      <AuthenticatedApp />
    </AppProvider>
  )
}
