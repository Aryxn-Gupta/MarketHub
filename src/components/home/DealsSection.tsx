import type { PublicProduct } from '../../types/product'
import { ProductCard } from '../ProductCard'

interface DealsSectionProps {
  products: PublicProduct[]
  onSelectProduct: (product: PublicProduct) => void
  onAddToCart?: (product: PublicProduct, message: string) => void
  title?: string
  subtitle?: string
}

function getDealProducts(products: PublicProduct[]): PublicProduct[] {
  return products
    .filter((p) => {
      const mrpRaw =
        p.specifications?.mrp ??
        p.specifications?.original_price ??
        p.specifications?.regular_price
      const originalPrice =
        typeof mrpRaw === 'number'
          ? mrpRaw
          : typeof mrpRaw === 'string'
          ? parseFloat(mrpRaw)
          : null
      const currentPrice = typeof p.price === 'number' ? p.price : parseFloat(String(p.price)) || 0
      return originalPrice !== null && !isNaN(originalPrice) && originalPrice > currentPrice
    })
    .slice(0, 8)
}

export function DealsSection({ products, onSelectProduct, onAddToCart, title, subtitle }: DealsSectionProps) {
  const dealProducts =
    products.length > 0 && products.some((p) => p.specifications?.badge || p.specifications?.original_price)
      ? products.slice(0, 8)
      : getDealProducts(products)

  if (dealProducts.length === 0) return null

  return (
    <section id="deals" className="homepage-section section-deals">
      <div className="container">
        <div className="deals-banner-card">
          <div className="deals-banner-content">
            <div className="section-eyebrow-wrapper">
              <span className="section-eyebrow-pill section-eyebrow-lime">⚡ LIMITED TIME SAVINGS</span>
            </div>
            <h2 className="deals-banner-title">
              {title || (
                <>
                  Today’s Best <span className="title-highlight-lime">Deals</span>
                </>
              )}
            </h2>
            <p className="deals-banner-subtitle">
              {subtitle || 'Authentic pricing direct from verified workshops. Genuine deals, no inflated markup.'}
            </p>
          </div>

          <div className="deals-banner-badge">
            <span className="deals-badge-highlight">Direct Maker Rates</span>
            <span className="deals-badge-sub">Zero Middleman Markup</span>
          </div>
        </div>

        <div className="deals-products-grid" role="region" aria-label="Best Deals Collection">
          {dealProducts.map((product) => (
            <ProductCard
              key={product.id}
              product={product}
              onSelectProduct={onSelectProduct}
              onAddToCart={onAddToCart}
              badgeText={(product.specifications?.badge as string) || "Deal"}
              showQuickAdd={true}
            />
          ))}
        </div>
      </div>
    </section>
  )
}
