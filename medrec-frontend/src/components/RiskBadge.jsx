import { AlertTriangle, CheckCircle, AlertCircle } from 'lucide-react';
import clsx from 'clsx';

/**
 * Risk Badge Component
 * @param {Object} props
 * @param {string} props.level - Risk level: 'Low' | 'Medium' | 'High'
 * @param {number} [props.score] - Optional risk score
 * @param {string} [props.scoreLabel] - Optional score label (e.g., percentage)
 * @param {string[]} [props.factors] - Optional risk factors for tooltip
 * @param {string} [props.size='md'] - Size: 'sm' | 'md' | 'lg'
 */
export default function RiskBadge({ level, score, scoreLabel, factors, size = 'md' }) {
  const sizeClasses = {
    sm: 'text-xs px-2 py-0.5',
    md: 'text-sm px-3 py-1',
    lg: 'text-base px-4 py-1.5',
  };

  const iconSizes = {
    sm: 'w-3 h-3',
    md: 'w-4 h-4',
    lg: 'w-5 h-5',
  };

  const getLevelConfig = () => {
    switch (level?.toLowerCase()) {
      case 'low':
        return {
          className: 'badge-low',
          icon: CheckCircle,
          label: 'Low Risk',
        };
      case 'medium':
        return {
          className: 'badge-medium',
          icon: AlertCircle,
          label: 'Medium Risk',
        };
      case 'high':
        return {
          className: 'badge-high',
          icon: AlertTriangle,
          label: 'High Risk',
        };
      default:
        return {
          className: 'badge bg-gray-500/10 text-gray-400 border-gray-500/20',
          icon: AlertCircle,
          label: 'Unknown',
        };
    }
  };

  const config = getLevelConfig();
  const Icon = config.icon;
  const scoreDisplay = scoreLabel !== undefined && scoreLabel !== null ? scoreLabel : score;
  const tooltipFactors = Array.isArray(factors)
    ? factors.reduce((acc, factor) => {
        const key = typeof factor === 'string' ? factor.trim().toLowerCase() : String(factor);
        if (acc.seen.has(key)) {
          return acc;
        }
        acc.seen.add(key);
        acc.items.push(factor);
        return acc;
      }, { items: [], seen: new Set() }).items
    : null;

  return (
    <div className="inline-flex items-center space-x-2">
      <span
        className={clsx(config.className, sizeClasses[size], 'inline-flex items-center space-x-1.5 font-semibold')}
        title={tooltipFactors ? `Risk Factors: ${tooltipFactors.join(', ')}` : undefined}
      >
        <Icon className={iconSizes[size]} />
        <span>{config.label}</span>
        {scoreDisplay !== undefined && scoreDisplay !== null && (
          <span className="ml-1">({scoreDisplay})</span>
        )}
      </span>
    </div>
  );
}
