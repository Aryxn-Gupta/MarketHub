import { useMemo } from 'react'
import type { PublicProduct } from '../../types/product'
import { resolveProductImageUrl } from '../../services/productService'

interface SellerDiscoverySectionProps {
  products: PublicProduct[]
  onNavigateToStore: (sellerId: number) => void
  title?: string
  subtitle?: string
}

interface DiscoveredSeller {
  sellerId: number
  storeName: string
  productCount: number
  sampleProducts: PublicProduct[]
  categories: string[]
}

export function SellerDiscoverySection({
  products,
  onNavigateToStore,
  title,
  subtitle,
}: SellerDiscoverySectionProps) {
  // Aggregate real sellers from loaded active storefront products
  const sellers = useMemo<DiscoveredSeller[]>(() => {
    const map = new Map<number, DiscoveredSeller>()

    for (const p of products) {
      if (p.seller_id) {
        const existing = map.get(p.seller_id)
        const catName = p.category_name || p.category || 'Specialty'
        if (existing) {
          existing.productCount += 1
          if (existing.sampleProducts.length < 3) {
            existing.sampleProducts.push(p)
          }
          if (!existing.categories.includes(catName) && existing.categories.length < 3) {
            existing.categories.push(catName)
          }
        } else {
          map.set(p.seller_id, {
            sellerId: p.seller_id,
            storeName: p.store_name || `Merchant Studio ${p.seller_id}`,
            productCount: 1,
            sampleProducts: [p],
            categories: [catName],
          })
        }
      }
    }

    return Array.from(map.values()).slice(0, 4)
  }, [products])

  if (sellers.length === 0) return null

  return (
    <section id="sellers" className="homepage-section section-sellers">
      <div className="container">
        <div className="homepage-section-header">
          <div className="section-eyebrow-wrapper">
            <span className="section-eyebrow-pill section-eyebrow-lime">MEET THE MAKERS</span>
          </div>
          <div className="section-header-row">
            <div>
              <h2 className="homepage-section-title">
                {title ? (
                  title
                ) : (
                  <>
                    Brand &amp; <span className="title-highlight-lime">Boutique</span> Discovery
                  </>
                )}
              </h2>
              <p className="homepage-section-subtitle">
                {subtitle || 'Support independent ateliers, craft studios, and verified makers directly'}
              </p>
            </div>
            <span className="section-meta-count">
              {sellers.length} {sellers.length === 1 ? 'Boutique' : 'Boutiques'} Featured
            </span>
          </div>
        </div>

        <div className="sellers-grid" role="region" aria-label="Featured Sellers">
          {sellers.map((seller) => (
            <div
              key={seller.sellerId}
              role="button"
              tabIndex={0}
              className="seller-discovery-card"
              onClick={() => onNavigateToStore(seller.sellerId)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  onNavigateToStore(seller.sellerId)
                }
              }}
              aria-label={`Visit ${seller.storeName}'s storefront`}
            >
              <div className="seller-card-header">
                <div className="seller-avatar-badge">
                  {seller.storeName.slice(0, 2).toUpperCase()}
                </div>
                <div className="seller-title-group">
                  <div className="seller-name-row">
                    <h3 className="seller-shop-name">{seller.storeName}</h3>
                    <span className="seller-verified-tag" title="Verified Independent Merchant">
                      <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z" />
                      </svg>
                      <span>Verified</span>
                    </span>
                  </div>
                  <span className="seller-stats-sub">
                    {seller.productCount} {seller.productCount === 1 ? 'Design Listed' : 'Designs Listed'}
                  </span>
                </div>
              </div>

              {/* Category tags */}
              <div className="seller-category-tags">
                {seller.categories.map((cat, i) => (
                  <span key={i} className="seller-tag-pill">
                    {cat}
                  </span>
                ))}
              </div>

              {/* Sample Product Previews */}
              <div className="seller-product-previews">
                {seller.sampleProducts.map((p) => {
                  const img = resolveProductImageUrl(p.image_url)
                  return (
                    <div key={p.id} className="seller-preview-thumb">
                      {img ? (
                        <img src={img} alt={p.name} loading="lazy" />
                      ) : (
                        <div className="seller-preview-placeholder">
                          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
                            <path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z" />
                          </svg>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>

              <div className="seller-card-action">
                <span>Visit Storefront</span>
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="5" y1="12" x2="19" y2="12" />
                  <polyline points="12 5 19 12 12 19" />
                </svg>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

