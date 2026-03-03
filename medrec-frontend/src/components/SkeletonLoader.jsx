/**
 * Skeleton loader for progressive UI rendering.
 *
 * Shows animated pulse placeholders while real data is loading,
 * giving users immediate visual feedback instead of a blank screen.
 */

const SkeletonPulse = ({ className = '' }) => (
  <div
    className={`animate-pulse rounded-lg bg-dark-700/60 ${className}`}
  />
);

/**
 * Skeleton placeholder for a single stat card.
 */
export const StatCardSkeleton = () => (
  <div className="card p-6">
    <div className="flex items-center justify-between">
      <div className="space-y-2">
        <SkeletonPulse className="h-3 w-24" />
        <SkeletonPulse className="h-8 w-12" />
      </div>
      <SkeletonPulse className="w-12 h-12 rounded-lg" />
    </div>
  </div>
);

/**
 * Skeleton placeholder for a table row.
 */
export const TableRowSkeleton = () => (
  <tr>
    <td className="px-6 py-4"><SkeletonPulse className="h-4 w-16" /></td>
    <td className="px-6 py-4"><SkeletonPulse className="h-4 w-20" /></td>
    <td className="px-6 py-4"><SkeletonPulse className="h-6 w-24 rounded-full" /></td>
    <td className="px-6 py-4"><SkeletonPulse className="h-5 w-16 rounded-full" /></td>
    <td className="px-6 py-4"><SkeletonPulse className="h-4 w-24" /></td>
  </tr>
);

/**
 * Full dashboard skeleton — renders 3 stat cards + 5 table rows.
 */
export const DashboardSkeleton = () => (
  <div className="space-y-6">
    {/* Header skeleton */}
    <div>
      <SkeletonPulse className="h-8 w-64 mb-2" />
      <SkeletonPulse className="h-4 w-96" />
    </div>

    {/* Stat cards skeleton */}
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      <StatCardSkeleton />
      <StatCardSkeleton />
      <StatCardSkeleton />
    </div>

    {/* Table skeleton */}
    <div className="card">
      <div className="p-6 border-b border-dark-700">
        <SkeletonPulse className="h-6 w-48 mb-2" />
        <SkeletonPulse className="h-3 w-64" />
      </div>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="bg-dark-900/50">
            <tr>
              {['w-20', 'w-24', 'w-20', 'w-16', 'w-24'].map((w, i) => (
                <th key={i} className="px-6 py-3">
                  <SkeletonPulse className={`h-3 ${w}`} />
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-dark-700">
            {Array.from({ length: 5 }).map((_, i) => (
              <TableRowSkeleton key={i} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  </div>
);

export default SkeletonPulse;
