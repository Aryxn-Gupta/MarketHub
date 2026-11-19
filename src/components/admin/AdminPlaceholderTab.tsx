/**
 * Props for the AdminPlaceholderTab component.
 */
interface AdminPlaceholderTabProps {
  title: string
  description: string
  moduleBadge?: string
  capabilities?: string[]
}

/**
 * Reusable placeholder card for commerce modules pending backend implementation
 * (e.g., Brand Management, Payment Transactions, Commissions, Settlements, Payouts, Coupons, Campaigns).
 */
export function AdminPlaceholderTab({
  title,
  description,
  moduleBadge = 'Coming Soon',
  capabilities = [],
}: AdminPlaceholderTabProps) {
  return (
    <div className="admin-card">
      <div className="admin-placeholder-box">
        <div className="admin-placeholder-icon">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect width="18" height="18" x="3" y="3" rx="2" />
            <path d="M3 9h18" />
            <path d="M9 21V9" />
          </svg>
        </div>
        <h2 className="admin-placeholder-title">{title}</h2>
        <p className="admin-placeholder-text">{description}</p>
        <span className="admin-placeholder-badge">{moduleBadge}</span>

        {capabilities.length > 0 && (
          <div className="admin-placeholder-roadmap">
            <h4 className="admin-placeholder-roadmap-title">
              Planned Capabilities Roadmap
            </h4>
            <ul className="admin-placeholder-roadmap-list">
              {capabilities.map((cap, i) => (
                <li key={i}>{cap}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}
