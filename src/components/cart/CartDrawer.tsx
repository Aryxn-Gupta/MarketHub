import { useState, useEffect } from 'react'
import { cartService, type CartItem } from '../../services/cartService'
import { resolveProductImageUrl } from '../../services/productService'
import { formatPrice } from '../../utils/currency'
import '../../styles/components/CartDrawer.css'

interface CartDrawerProps {
  isOpen: boolean
  onClose: () => void
  onOpenCheckout: () => void
  onNavigateHome?: () => void
}

export function CartDrawer({
  isOpen,
  onClose,
  onOpenCheckout,
  onNavigateHome,
}: CartDrawerProps) {
  const [cartItems, setCartItems] = useState<CartItem[]>(() => cartService.getCart())

  useEffect(() => {
    // Reactive listener for cart updates
    const handleCartUpdated = (e: CustomEvent<{ cart: CartItem[] }>) => {
      setCartItems(e.detail.cart)
    }

    window.addEventListener(
      'markethub:cart-updated',
      handleCartUpdated as EventListener
    )
    return () => {
      window.removeEventListener(
        'markethub:cart-updated',
        handleCartUpdated as EventListener
      )
    }
  }, [])

  if (!isOpen) return null

  const totalCount = cartItems.reduce((acc, item) => acc + item.quantity, 0)
  const subtotal = cartItems.reduce((acc, item) => acc + item.price * item.quantity, 0)
  const hasUnavailableItems = cartItems.some(
    (item) => item.isAvailable === false || item.maxStock <= 0
  )

  // Group items by store / seller
  const groupedByStore = cartItems.reduce((acc, item) => {
    const store = item.storeName || 'Boutique Merchant'
    if (!acc[store]) acc[store] = []
    acc[store].push(item)
    return acc
  }, {} as Record<string, CartItem[]>)

  const handleUpdateQty = (id: string, newQty: number) => {
    cartService.updateQuantity(id, newQty)
  }

  const handleRemove = (id: string) => {
    cartService.removeFromCart(id)
  }

  const handleClear = () => {
    cartService.clearCart()
  }

  const handleProceed = () => {
    onClose()
    onOpenCheckout()
  }

  return (
    <div className="cart-drawer-overlay" onClick={onClose}>
      <aside
        className="cart-drawer"
        role="dialog"
        aria-label="Shopping Bag"
        aria-modal="true"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="cart-drawer-header">
          <div className="cart-drawer-title-row">
            <h2 className="cart-drawer-title">Shopping Bag</h2>
            <span className="cart-drawer-badge">{totalCount}</span>
          </div>
          <button
            type="button"
            className="cart-drawer-close"
            onClick={onClose}
            aria-label="Close bag"
          >
            ✕
          </button>
        </div>

        <div className="cart-drawer-body">
          {cartItems.length === 0 ? (
            <div className="cart-drawer-empty">
              <div className="cart-drawer-empty-icon" aria-hidden="true">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z" />
              <path d="M3 6h18" />
              <path d="M16 10a4 4 0 0 1-8 0" />
            </svg>
          </div>
              <h3>Your bag is empty</h3>
              <p>Explore our curated collections of handcrafted essentials and unique wares.</p>
              {onNavigateHome && (
                <button
                  type="button"
                  className="cart-btn-checkout"
                  onClick={() => {
                    onClose()
                    onNavigateHome()
                  }}
                >
                  Explore Products
                </button>
              )}
            </div>
          ) : (
            Object.entries(groupedByStore).map(([storeName, items]) => (
              <div key={storeName} className="cart-group">
                <div className="cart-group-header">
                  
                  <span>Fulfilled by: <strong>{storeName}</strong></span>
                </div>
                {items.map((item) => {
                  const resolvedImg = resolveProductImageUrl(item.imageUrl)
                  return (
                    <div key={item.id} className="cart-item">
                      <img
                        src={resolvedImg || 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="68" height="68"%3E%3Crect width="68" height="68" fill="%2323272C"/%3E%3C/svg%3E'}
                        alt={item.name}
                        className="cart-item-img"
                        loading="lazy"
                        onError={(e) => {
                          e.currentTarget.onerror = null
                          e.currentTarget.src =
                            'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="68" height="68"%3E%3Crect width="68" height="68" fill="%2323272C"/%3E%3C/svg%3E'
                        }}
                      />
                      <div className="cart-item-details">
                        <span className="cart-item-name" title={item.name}>{item.name}</span>
                        {item.variant && (
                          <span className="cart-item-variant">Variant: {item.variant}</span>
                        )}
                        {(item.isAvailable === false || item.maxStock <= 0) && (
                          <span style={{ color: '#ef4444', fontSize: '0.75rem', fontWeight: 600, display: 'block', marginTop: '2px' }}>
                            Unavailable / Out of Stock
                          </span>
                        )}
                        <div className="cart-item-price-row">
                          <span className="cart-item-price">{formatPrice(item.price * item.quantity)}</span>
                          <div className="cart-item-qty-control">
                            <button
                              type="button"
                              className="cart-item-qty-btn"
                              onClick={() => handleUpdateQty(item.id, item.quantity - 1)}
                              aria-label="Decrease quantity"
                            >
                              -
                            </button>
                            <span className="cart-item-qty-val">{item.quantity}</span>
                            <button
                              type="button"
                              className="cart-item-qty-btn"
                              disabled={item.quantity >= item.maxStock}
                              onClick={() => handleUpdateQty(item.id, item.quantity + 1)}
                              aria-label="Increase quantity"
                            >
                              +
                            </button>
                          </div>
                          <button
                            type="button"
                            className="cart-item-remove-btn"
                            onClick={() => handleRemove(item.id)}
                            title="Remove item"
                            aria-label={`Remove ${item.name} from cart`}
                          >
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M3 6h18" />
                              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                            </svg>
                          </button>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            ))
          )}
        </div>

        {cartItems.length > 0 && (
          <div className="cart-drawer-footer">
            <div className="cart-drawer-summary-row">
              <span>Subtotal</span>
              <span>{formatPrice(subtotal)}</span>
            </div>
            <div className="cart-drawer-summary-row">
              <span>Shipping</span>
              <span style={{ color: 'var(--color-lime-text)' }}>Calculated at checkout</span>
            </div>
            <div className="cart-drawer-summary-row cart-drawer-total-row">
              <span>Estimated Total</span>
              <span className="cart-drawer-total-amount">{formatPrice(subtotal)}</span>
            </div>
            {hasUnavailableItems && (
              <div style={{ color: '#ef4444', fontSize: '0.8rem', padding: '6px 0', textAlign: 'center', fontWeight: 500 }}>
                Please remove unavailable item(s) before checkout.
              </div>
            )}
            <button
              type="button"
              className="cart-btn-checkout"
              disabled={hasUnavailableItems}
              onClick={handleProceed}
            >
              <span>Proceed to Checkout</span>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <path d="m9 18 6-6-6-6" />
              </svg>
            </button>
            <button
              type="button"
              className="cart-btn-clear"
              onClick={handleClear}
            >
              Empty Bag
            </button>
          </div>
        )}
      </aside>
    </div>
  )
}
