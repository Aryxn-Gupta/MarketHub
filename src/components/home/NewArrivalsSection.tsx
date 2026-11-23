import { useMemo } from 'react'
import type { PublicProduct } from '../../types/product'
import { ProductCard } from '../ProductCard'

interface NewArrivalsSectionProps {
  products: PublicProduct[]
  onSelectProduct: (product: PublicProduct) => void
  onAddToCart?: (product: PublicProduct, message: string) => void
  title?: string
  subtitle?: string
}

export function NewArrivalsSection({
  products,
  onSelectProduct,
  onAddToCart,
  title,
  subtitle,
}: NewArrivalsSectionProps) {
  const newArrivals = useMemo(() => {
    return products.slice(0, 8)
  }, [products])

  if (newArrivals.length === 0) return null

  return (
    <section id="arrivals" className="homepage-section section-arrivals">
      <div className="container">
        <div className="homepage-section-header">
          <div className="section-eyebrow-wrapper">
            <span className="section-eyebrow-pill section-eyebrow-lime">FRESH DROPS</span>
          </div>
          <div className="section-header-row">
            <div>
              <h2 className="homepage-section-title">
                {title || (
                  <>
                    New <span className="title-highlight-lime">Arrivals</span>
                  </>
                )}
              </h2>
              <p className="homepage-section-subtitle">
                {subtitle || 'The latest creations freshly published by our community of approved boutique sellers'}
              </p>
            </div>
            <span className="section-meta-count">Just Added This Week</span>
          </div>
        </div>

        <div className="arrivals-grid" role="region" aria-label="New arrivals">
          {newArrivals.map((product) => (
            <ProductCard
              key={product.id}
              product={product}
              onSelectProduct={onSelectProduct}
              onAddToCart={onAddToCart}
              badgeText={(product.specifications?.badge as string) || "New Drop"}
              showQuickAdd={true}
            />
          ))}
        </div>
      </div>
    </section>
  )
}

