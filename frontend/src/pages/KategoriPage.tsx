import { useCallback, useEffect, useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { apiFetch } from '../api/client'
import type { Category, CategoryType } from '../types'

interface CategoryRule {
  id: number
  keyword: string
  category_id: number
  category_name: string | null
  category_type: CategoryType | null
  priority: number
}

interface KategoriPageProps {
  categories: Category[]
  onChanged: () => void
}

export function KategoriPage({ categories, onChanged }: KategoriPageProps) {
  const [rules, setRules] = useState<CategoryRule[]>([])
  const [catName, setCatName] = useState('')
  const [catType, setCatType] = useState<CategoryType>('keluar')
  const [catColor, setCatColor] = useState('#6366f1')

  const [keyword, setKeyword] = useState('')
  const [ruleCatId, setRuleCatId] = useState<number | ''>('')
  const [priority, setPriority] = useState('10')
  const [error, setError] = useState<string | null>(null)

  const loadRules = useCallback(async () => {
    try {
      const res = await apiFetch<CategoryRule[]>('/api/category-rules')
      setRules(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat aturan kategori.')
    }
  }, [])

  useEffect(() => {
    loadRules()
  }, [loadRules])

  const handleAddCategory = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!catName.trim()) return
    setError(null)
    try {
      await apiFetch('/api/categories', {
        method: 'POST',
        body: JSON.stringify({ name: catName.trim(), type: catType, color: catColor, icon: 'tag' }),
      })
      setCatName('')
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menambah kategori.')
    }
  }

  const handleDeleteCategory = async (id: number) => {
    try {
      await apiFetch(`/api/categories/${id}`, { method: 'DELETE' })
      onChanged()
      loadRules()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus kategori.')
    }
  }

  const handleAddRule = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!keyword.trim() || !ruleCatId) return
    setError(null)
    try {
      await apiFetch('/api/category-rules', {
        method: 'POST',
        body: JSON.stringify({
          keyword: keyword.trim().toLowerCase(),
          category_id: Number(ruleCatId),
          priority: Number(priority) || 0,
        }),
      })
      setKeyword('')
      loadRules()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menambah aturan otomatis.')
    }
  }

  const handleDeleteRule = async (id: number) => {
    try {
      await apiFetch(`/api/category-rules/${id}`, { method: 'DELETE' })
      loadRules()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus aturan.')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Kategori & Aturan Otomatis</h1>
        <p className="mt-0.5 text-sm text-muted">
          Kelola daftar kategori serta aturan kata kunci untuk bot Telegram dan impor mutasi.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      {/* Kategori */}
      <div className="card-surface rounded-2xl p-5 space-y-4">
        <h2 className="text-base font-bold">Daftar Kategori</h2>
        <form onSubmit={handleAddCategory} className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            type="text"
            required
            value={catName}
            onChange={(e) => setCatName(e.target.value)}
            placeholder="Nama kategori baru"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <select
            value={catType}
            onChange={(e) => setCatType(e.target.value as CategoryType)}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="keluar">Pengeluaran</option>
            <option value="masuk">Pemasukan</option>
          </select>
          <input
            type="color"
            value={catColor}
            onChange={(e) => setCatColor(e.target.value)}
            className="h-10 w-full cursor-pointer rounded-xl border border-border bg-bg px-1 py-1"
            title="Warna kategori"
          />
          <button
            type="submit"
            className="flex items-center justify-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" /> Tambah
          </button>
        </form>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {categories.map((c) => (
            <div
              key={c.id}
              className="flex items-center justify-between rounded-xl border border-border bg-surface-elevated/40 px-3.5 py-2.5"
            >
              <div className="flex items-center gap-2.5">
                <span className="h-3 w-3 rounded-full" style={{ backgroundColor: c.color }} />
                <div>
                  <div className="text-sm font-semibold">{c.name}</div>
                  <div className="text-[11px] capitalize text-muted">{c.type}</div>
                </div>
              </div>
              {!c.is_default && (
                <button
                  type="button"
                  onClick={() => handleDeleteCategory(c.id)}
                  className="rounded-lg p-1 text-muted hover:text-danger"
                  title="Hapus kategori"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Aturan Kata Kunci */}
      <div className="card-surface rounded-2xl p-5 space-y-4">
        <div>
          <h2 className="text-base font-bold">Aturan Kata Kunci Otomatis</h2>
          <p className="text-xs text-muted">
            Prioritas lebih tinggi dicek lebih dulu saat bot menebak kategori transaksi.
          </p>
        </div>

        <form onSubmit={handleAddRule} className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            type="text"
            required
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="Kata kunci (mis. indomaret)"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <select
            required
            value={ruleCatId}
            onChange={(e) => setRuleCatId(e.target.value ? Number(e.target.value) : '')}
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          >
            <option value="">Pilih kategori</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.type})
              </option>
            ))}
          </select>
          <input
            type="number"
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
            placeholder="Prioritas"
            className="rounded-xl border border-border bg-bg px-3 py-2 text-sm text-text outline-none focus:border-accent"
          />
          <button
            type="submit"
            className="flex items-center justify-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-sm font-bold text-accent-text hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" /> Tambah Aturan
          </button>
        </form>

        {rules.length === 0 ? (
          <p className="py-4 text-center text-sm text-muted">
            Belum ada aturan kustom. Bot sementara memakai kamus kata kunci bawaan.
          </p>
        ) : (
          <div className="space-y-2">
            {rules.map((r) => (
              <div
                key={r.id}
                className="flex items-center justify-between rounded-xl border border-border bg-surface-elevated/40 px-4 py-2.5 text-sm"
              >
                <div>
                  <span className="font-mono font-semibold text-accent">"{r.keyword}"</span>
                  <span className="mx-2 text-muted">→</span>
                  <span className="font-semibold">{r.category_name}</span>
                  <span className="ml-2 text-xs text-muted">(prioritas {r.priority})</span>
                </div>
                <button
                  type="button"
                  onClick={() => handleDeleteRule(r.id)}
                  className="rounded-lg p-1.5 text-muted hover:bg-danger/10 hover:text-danger"
                  title="Hapus aturan"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
