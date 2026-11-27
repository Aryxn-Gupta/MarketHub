import { useState } from 'react'
import { API_BASE_URL } from '../../constants/auth'
import { cartService } from '../../services/cartService'
import { resolveProductImageUrl } from '../../services/productService'
import { formatPrice } from '../../utils/currency'
import type { PublicProduct } from '../../types/product'

interface AiBundleModalProps {
  isOpen: boolean
  initialPrompt?: string
  onClose: () => void
}

interface BundleResponse {
  bundle_title: string
  summary: string
  slot_queries: string[]
  items: PublicProduct[]
  total_price: number
  budget?: number | null
  within_budget: boolean
  provider?: string | null
  fallback_used?: boolean
}

const EXAMPLE_PROMPTS = [
  'Minimalist work from home desk setup',
  'Gift for a coffee and book lover',
  'Cozy winter weekend outfit',
]

export function AiBundleModal({ isOpen, initialPrompt = '', onClose }: AiBundleModalProps) {
  const [prompt, setPrompt] = useState(initialPrompt)
  const [budgetInput, setBudgetInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [bundle, setBundle] = useState<BundleResponse | null>(null)
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set())
  const [addedMessage, setAddedMessage] = useState<string | null>(null)

  if (!isOpen) return null

  const handleGenerate = async (overridePrompt?: string) => {
    const activePrompt = (overridePrompt ?? prompt).trim()
    if (activePrompt.length < 2) {
      setError('Please describe your setup, occasion, or gift idea.')
      return
    }
    if (overridePrompt !== undefined) setPrompt(overridePrompt)

    const parsedBudget = budgetInput.trim() ? Number(budgetInput.trim()) : undefined
    if (parsedBudget !== undefined && (isNaN(parsedBudget) || parsedBudget <= 0)) {
      setError('Please enter a valid positive budget.')
      return
    }

    setIsLoading(true)
    setError(null)
    setAddedMessage(null)

    try {
      const res = await fetch(`${API_BASE_URL}/api/search/bundle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ prompt: activePrompt, budget: parsedBudget ?? null }),
      })
      if (!res.ok) {
        throw new Error(`Bundle generation failed (HTTP ${res.status})`)
      }
      const data: BundleResponse = await res.json()
      setBundle(data)
      setSelectedIds(new Set((data.items || []).map((i) => i.id)))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to build bundle right now.')
    } finally {
      setIsLoading(false)
    }
  }

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const selectedItems = (bundle?.items || []).filter((i) => selectedIds.has(i.id))
  const selectedTotal = selectedItems.reduce((sum, i) => sum + Number(i.price || 0), 0)

  const handleAddBundleToBag = () => {
    if (selectedItems.length === 0) return
    for (const item of selectedItems) {
      cartService.addToCart({
        productId: item.id,
        name: item.name,
        price: item.price,
        imageUrl: item.image_url || '',
        quantity: 1,
        maxStock: item.stock_quantity || 10,
        isAvailable: item.is_in_stock,
        sellerId: item.seller_id ?? undefined,
        storeName: item.store_name ?? undefined,
      })
    }
    setAddedMessage(`Added ${selectedItems.length} item(s) to your Shopping Bag!`)
  }

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1200,
        background: 'rgba(0, 0, 0, 0.55)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '1rem',
      }}
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="AI Bundle Builder"
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '100%',
          maxWidth: '640px',
          maxHeight: '88vh',
          overflowY: 'auto',
          background: 'var(--bg-surface, #FFFFFF)',
          color: 'var(--text-primary, #1A1D1F)',
          borderRadius: '14px',
          padding: '1.5rem',
          boxShadow: '0 20px 50px rgba(0,0,0,0.25)',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
          <h2 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 700 }}>AI Bundle & Setup Builder</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close bundle builder"
            style={{
              background: 'transparent',
              border: 'none',
              fontSize: '1.2rem',
              cursor: 'pointer',
              color: 'var(--text-secondary, #4A5056)',
            }}
          >
            ✕
          </button>
        </div>
        <p style={{ margin: '0 0 1rem', fontSize: '0.88rem', color: 'var(--text-muted, #6C727A)' }}>
          Describe an occasion, room setup, or gift idea and AI will curate matching in-stock items from our catalog.
        </p>

        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.85rem' }}>
          {EXAMPLE_PROMPTS.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => void handleGenerate(ex)}
              style={{
                padding: '0.35rem 0.7rem',
                borderRadius: '999px',
                border: '1px solid var(--border-medium, rgba(0,0,0,0.15))',
                background: 'var(--bg-primary, #F8F9FA)',
                color: 'var(--text-primary, #1A1D1F)',
                fontSize: '0.78rem',
                cursor: 'pointer',
              }}
            >
              {ex}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            void handleGenerate()
          }}
          style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}
        >
          <input
            type="text"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="e.g. Minimalist WFH desk setup"
            style={{
              flex: '1 1 240px',
              padding: '0.6rem 0.85rem',
              borderRadius: '8px',
              border: '1px solid var(--border-medium, rgba(0,0,0,0.18))',
              background: 'var(--bg-primary, #F8F9FA)',
              color: 'var(--text-primary, #1A1D1F)',
              fontSize: '0.9rem',
            }}
          />
          <input
            type="number"
            min="1"
            value={budgetInput}
            onChange={(e) => setBudgetInput(e.target.value)}
            placeholder="Max ₹ (optional)"
            style={{
              width: '130px',
              padding: '0.6rem 0.75rem',
              borderRadius: '8px',
              border: '1px solid var(--border-medium, rgba(0,0,0,0.18))',
              background: 'var(--bg-primary, #F8F9FA)',
              color: 'var(--text-primary, #1A1D1F)',
              fontSize: '0.9rem',
            }}
          />
          <button
            type="submit"
            disabled={isLoading}
            className="btn-primary"
            style={{ padding: '0.6rem 1.1rem', borderRadius: '8px', fontWeight: 700, cursor: 'pointer' }}
          >
            {isLoading ? 'Curating...' : 'Curate'}
          </button>
        </form>

        {error && (
          <div style={{ color: '#ef4444', fontSize: '0.85rem', marginBottom: '0.75rem' }}>{error}</div>
        )}

        {bundle && (
          <div>
            <div style={{ marginBottom: '0.75rem' }}>
              <div style={{ fontWeight: 700, fontSize: '1rem' }}>{bundle.bundle_title}</div>
              {bundle.summary && (
                <div style={{ fontSize: '0.83rem', color: 'var(--text-muted, #6C727A)' }}>{bundle.summary}</div>
              )}
            </div>

            {bundle.items.length === 0 ? (
              <div style={{ padding: '1rem', borderRadius: '8px', background: 'var(--bg-primary, #F8F9FA)', fontSize: '0.88rem' }}>
                No in-stock catalog items matched within that budget. Try broadening your request or increasing the budget.
              </div>
            ) : (
              <>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', marginBottom: '1rem' }}>
                  {bundle.items.map((item) => {
                    const checked = selectedIds.has(item.id)
                    const img = resolveProductImageUrl(item.image_url)
                    return (
                      <label
                        key={item.id}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.75rem',
                          padding: '0.65rem 0.8rem',
                          borderRadius: '10px',
                          border: '1px solid var(--border-subtle, rgba(0,0,0,0.1))',
                          cursor: 'pointer',
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleSelect(item.id)}
                        />
                        <img
                          src={img || 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="48" height="48"%3E%3Crect width="48" height="48" fill="%2323272C"/%3E%3C/svg%3E'}
                          alt={item.name}
                          style={{ width: '48px', height: '48px', borderRadius: '6px', objectFit: 'cover' }}
                        />
                        <div style={{ flex: 1, minWidth: 0 }}>
                          <div style={{ fontWeight: 600, fontSize: '0.88rem' }}>{item.name}</div>
                          <div style={{ fontSize: '0.76rem', color: 'var(--text-muted, #6C727A)' }}>
                            {item.category_name || item.category || 'Catalog'}
                          </div>
                        </div>
                        <div style={{ fontWeight: 700, fontSize: '0.9rem', color: 'var(--color-lime-text, #15803D)' }}>
                          {formatPrice(item.price)}
                        </div>
                      </label>
                    )
                  })}
                </div>

                {addedMessage && (
                  <div style={{ color: '#15803D', fontSize: '0.85rem', fontWeight: 600, marginBottom: '0.65rem' }}>
                    {addedMessage}
                  </div>
                )}

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <div style={{ fontWeight: 700, fontSize: '0.95rem' }}>
                    Bundle Total ({selectedItems.length} items): {formatPrice(selectedTotal)}
                  </div>
                  <button
                    type="button"
                    disabled={selectedItems.length === 0}
                    onClick={handleAddBundleToBag}
                    className="btn-primary"
                    style={{ padding: '0.6rem 1.2rem', borderRadius: '8px', fontWeight: 700, cursor: 'pointer' }}
                  >
                    Add Bundle to Bag
                  </button>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
