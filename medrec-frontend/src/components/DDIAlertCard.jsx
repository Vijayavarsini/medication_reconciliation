import { AlertTriangle, FileText, ShieldAlert } from 'lucide-react';
import clsx from 'clsx';

/**
 * Drug-Drug Interaction Alert Card
 * @param {Object} props
 * @param {Object} props.alert - DDI alert data
 * @param {string} props.alert.drug_a - First drug
 * @param {string} props.alert.drug_b - Second drug
 * @param {string} props.alert.risk - Risk level
 * @param {string} [props.alert.source] - Source of interaction data
 * @param {string} [props.alert.evidence] - Evidence description
 * @param {Function} [props.onOverride] - Override button callback
 * @param {boolean} [props.canOverride=true] - Show override button
 */
export default function DDIAlertCard({ alert, onOverride, canOverride = true }) {
  const { drug_a, drug_b, risk, source, evidence } = alert;

  const getRiskColor = () => {
    switch (risk?.toLowerCase()) {
      case 'high':
      case 'contraindicated':
        return 'border-red-500/30 bg-red-500/5';
      case 'medium':
      case 'moderate':
        return 'border-amber-500/30 bg-amber-500/5';
      case 'low':
      case 'minor':
        return 'border-yellow-500/30 bg-yellow-500/5';
      default:
        return 'border-dark-600 bg-dark-800/50';
    }
  };

  const getRiskBadgeColor = () => {
    switch (risk?.toLowerCase()) {
      case 'high':
      case 'contraindicated':
        return 'badge-high';
      case 'medium':
      case 'moderate':
        return 'badge-medium';
      case 'low':
      case 'minor':
        return 'badge bg-yellow-500/10 text-yellow-400 border-yellow-500/20';
      default:
        return 'badge bg-gray-500/10 text-gray-400 border-gray-500/20';
    }
  };

  return (
    <div className={clsx('alert-card border-l-4', getRiskColor())}>
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-start space-x-3 flex-1">
          <div className="mt-0.5">
            <ShieldAlert className="w-5 h-5 text-red-400" />
          </div>
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-white mb-1">
              Drug-Drug Interaction
            </h3>
            <div className="flex items-center space-x-2 mb-2">
              <span className={getRiskBadgeColor()}>
                {risk || 'Unknown Risk'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Drugs */}
      <div className="mt-3 space-y-2">
        <div className="flex items-center space-x-2">
          <span className="text-xs text-dark-400 w-16">Drug A:</span>
          <span className="text-sm font-medium text-primary-400">{drug_a}</span>
        </div>
        <div className="flex items-center space-x-2">
          <span className="text-xs text-dark-400 w-16">Drug B:</span>
          <span className="text-sm font-medium text-primary-400">{drug_b}</span>
        </div>
      </div>

      {/* Evidence */}
      {evidence && (
        <div className="mt-3 p-3 bg-dark-700/50 rounded border border-dark-600">
          <div className="flex items-start space-x-2">
            <FileText className="w-4 h-4 text-dark-400 mt-0.5 flex-shrink-0" />
            <p className="text-xs text-dark-300 leading-relaxed">{evidence}</p>
          </div>
        </div>
      )}

      {/* Source */}
      {source && (
        <div className="mt-2 text-xs text-dark-400">
          Source: <span className="text-dark-300">{source}</span>
        </div>
      )}

      {/* Override Button */}
      {canOverride && onOverride && (
        <div className="mt-4 pt-3 border-t border-dark-700">
          <button
            onClick={() => onOverride(alert)}
            className="btn-secondary text-sm w-full"
          >
            Override Alert
          </button>
        </div>
      )}
    </div>
  );
}
