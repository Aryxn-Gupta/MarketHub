import { useState, useEffect, useMemo } from 'react'
import type { PublicStoreProfileResponse } from '../../types/order'
import type { PublicProduct } from '../../types/product'
import { storeService } from '../../services/storeService'
import { resolveProductImageUrl } from '../../services/productService'
import '../../styles/components/SellerStorePage.css'

interface SellerStorePageProps {
  sellerId: number
  onSelectProduct: (product: PublicProduct) => void
  onNavigateHome: () => void
}

export function SellerStorePage({
  sellerId,
  onSelectProduct,
  onNavigateHome,
}: SellerStorePageProps) {
  const [profile, setProfile] = useState<PublicStoreProfileResponse | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [selectedCategory, setSelectedCategory] = useState<string>('ALL')
  const [searchQuery, setSearchQuery] = useState('')

  useEffect(() => {
    let isSubscribed = true
    storeService.getPublicStoreProfile(sellerId)
      .then((data) => {
        if (isSubscribed) {
          setProfile(data)
          setIsLoading(false)
        }
      })
      .catch((err) => {
        if (isSubscribed) {
          setError(err instanceof Error ? err.message : 'Could not find merchant boutique.')
          setIsLoading(false)
        }
      })

    window.scrollTo({ top: 0, behavior: 'smooth' })
    return () => {
      isSubscribed = false
    }
  }, [sellerId])

  // Extract distinct categories from seller's active products
  const categories = useMemo(() => {
    if (!profile) return []
    const set = new Set<string>()
    profile.products.forEach((p: PublicProduct) => {
      const cat = p.category_name || (p as unknown as { category?: string }).category
      if (cat) set.add(cat)
    })
    return Array.from(set)
  }, [profile])

  // Filter products by category and in-store search
  const filteredProducts = useMemo(() => {
    if (!profile) return []
    return profile.products.filter((p: PublicProduct) => {
      const cat = p.category_name || (p as unknown as { category?: string }).category
      if (selectedCategory !== 'ALL' && cat !== selectedCategory) return false
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase()
        const matchName = p.name.toLowerCase().includes(q)
        const matchDesc = p.description?.toLowerCase().includes(q)
        if (!matchName && !matchDesc) return false
      }
      return true
    })
  }, [profile, selectedCategory, searchQuery])

  if (isLoading) {
    return (
      <div className="store-page" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
        <div style={{ textAlign: 'center', color: 'var(--text-muted)' }}>
          <div className="seller-spinner" style={{ margin: '0 auto 1rem' }} />
          <span>Loading merchant boutique storefront...</span>
        </div>
      </div>
    )
  }

  if (error || !profile) {
    return (
      <div className="store-page" style={{ padding: '5rem 1.5rem', textAlign: 'center' }}>
        <h2 style={{ color: 'var(--text-primary)', marginBottom: '1rem' }}>Boutique Not Found</h2>
        <p style={{ color: 'var(--text-muted)', marginBottom: '2rem' }}>{error || 'This merchant boutique does not exist or has no active listings.'}</p>
        <button
          type="button"
          className="cart-btn-checkout"
          style={{ maxWidth: '240px', margin: '0 auto' }}
          onClick={onNavigateHome}
        >
          Return to Marketplace
        </button>
      </div>
    )
  }

  return (
    <div className="store-page">
      {/* Banner */}
      <div
        className="store-banner"
        style={{
          backgroundImage: profile.banner_url ? `url(${profile.banner_url})` : undefined,
        }}
      >
        <div className="store-banner-overlay" />
      </div>

      {/* Header Info */}
      <div className="container store-header-container">
        <div className="store-header-card">
          <div className="store-logo-wrapper">
            {profile.logo_url ? (
              <img src={profile.logo_url} alt={profile.shop_name} className="store-logo-img" />
            ) : (
              <span className="store-logo-placeholder">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z" />
                  <path d="M3 6h18" />
                  <path d="M16 10a4 4 0 0 1-8 0" />
                </svg>
              </span>
            )}
          </div>

          <div className="store-info-content">
            <div className="store-title-row">
              <h1 className="store-name">{profile.shop_name}</h1>
            </div>

            <div className="store-meta-row">
              {profile.city && profile.state && (
                <span>{profile.city}, {profile.state}</span>
              )}
              {profile.member_since && (
                <span>Member since {profile.member_since}</span>
              )}
              <span>
                {profile.has_sufficient_ratings && profile.average_rating ? (
                  <strong style={{ color: '#FACC15' }}>★ {profile.average_rating.toFixed(1)} ({profile.total_reviews} reviews)</strong>
                ) : (
                  <span>New Seller</span>
                )}
              </span>
              <span>{profile.products.length} Active Listings</span>
            </div>

            {profile.business_description && (
              <p className="store-desc">{profile.business_description}</p>
            )}
          </div>

          <div>
            <button
              type="button"
              className="cart-btn-clear"
              style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.6rem 1.25rem' }}
              onClick={onNavigateHome}
            >
              <span>← Marketplace</span>
            </button>
          </div>
        </div>

        {/* Filter and In-Store Search Bar */}
        <div className="store-filter-bar">
          <div className="store-category-pills">
            <button
              type="button"
              className={`store-cat-pill ${selectedCategory === 'ALL' ? 'is-active' : ''}`}
              onClick={() => setSelectedCategory('ALL')}
            >
              All Items ({profile.products.length})
            </button>
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                className={`store-cat-pill ${selectedCategory === cat ? 'is-active' : ''}`}
                onClick={() => setSelectedCategory(cat)}
              >
                {cat}
              </button>
            ))}
          </div>

          <div style={{ maxWidth: '280px', width: '100%' }}>
            <input
              type="text"
              placeholder={`Search ${profile.shop_name}...`}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="checkout-form-input"
              style={{ width: '100%' }}
            />
          </div>
        </div>

        {/* Products Grid */}
        {filteredProducts.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '4rem 1rem', color: 'var(--text-muted)' }}>
            <p>No products match your filter criteria in this boutique.</p>
          </div>
        ) : (
          <div className="store-products-grid">
            {filteredProducts.map((product: PublicProduct) => {
              const imgUrl = resolveProductImageUrl(product.image_url)
              const priceNum = typeof product.price === 'number' ? product.price : parseFloat(String(product.price)) || 0
              return (
                <div
                  key={product.id}
                  className="store-product-card"
                  onClick={() => onSelectProduct(product)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter') onSelectProduct(product) }}
                >
                  <div className="store-product-img-box">
                    <img
                      src={imgUrl || 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="300" height="300"%3E%3Crect width="300" height="300" fill="%2323272C"/%3E%3C/svg%3E'}
                      alt={product.name}
                      className="store-product-img"
                      loading="lazy"
                    />
                  </div>
                  <div className="store-product-info">
                    <div className="store-product-name" title={product.name}>{product.name}</div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                      {product.category_name || (product as unknown as { category?: string }).category || 'Curated'}
                    </div>
                    <div className="store-product-price">
                      ${priceNum.toFixed(2)}
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
