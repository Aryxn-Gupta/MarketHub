import {
  SellerDashboardPage,
  type SellerDashboardProps,
} from '../../pages/seller/SellerDashboardPage'

export type { SellerDashboardProps }

/**
 * Backward-compatible wrapper for SellerDashboard.
 * Canonical implementation resides in src/pages/seller/SellerDashboardPage.tsx.
 */
export function SellerDashboard(props: SellerDashboardProps) {
  return <SellerDashboardPage {...props} />
}

export default SellerDashboard
