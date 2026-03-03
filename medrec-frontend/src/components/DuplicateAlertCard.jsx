import { Copy, Pill, AlertCircle } from 'lucide-react';

/**
 * Duplicate Therapy Alert Card
 * @param {Object} props
 * @param {Object} props.alert - Duplicate alert data
 * @param {string} props.alert.therapeutic_class - Therapeutic class
 * @param {string[]} props.alert.drugs - List of duplicate drugs
 * @param {string} [props.alert.risk] - Risk level
 * @param {string} [props.alert.reason] - Reason for duplication concern
 * @param {Function} [props.onOverride] - Override button callback
 * @param {boolean} [props.canOverride=true] - Show override button
 */
export default function DuplicateAlertCard({ alert, onOverride, canOverride = true }) {
  const { therapeutic_class, drugs, risk, reason } = alert;

  return (
    <div className="alert-card border-l-4 border-amber-500/30 bg-amber-500/5">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-start space-x-3 flex-1">
          <div className="mt-0.5">
            <Copy className="w-5 h-5 text-amber-400" />
          </div>
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-white mb-1">
              Therapeutic Duplication
            </h3>
            {risk && (
              <span className="badge-medium">
                {risk}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Therapeutic Class */}
      <div className="mt-3">
        <div className="flex items-center space-x-2 mb-2">
          <Pill className="w-4 h-4 text-dark-400" />
          <span className="text-xs text-dark-400">Therapeutic Class:</span>
        </div>
        <p className="text-sm font-medium text-primary-400 ml-6">
          {therapeutic_class}
        </p>
      </div>

      {/* Duplicate Drugs */}
      <div className="mt-3">
        <p className="text-xs text-dark-400 mb-2">Duplicate Medications:</p>
        <div className="space-y-1 ml-2">
          {drugs?.map((drug, index) => (
            <div key={index} className="flex items-center space-x-2">
              <div className="w-1.5 h-1.5 bg-amber-400 rounded-full" />
              <span className="text-sm text-white">{drug}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Reason */}
      {reason && (
        <div className="mt-3 p-3 bg-dark-700/50 rounded border border-dark-600">
          <div className="flex items-start space-x-2">
            <AlertCircle className="w-4 h-4 text-amber-400 mt-0.5 flex-shrink-0" />
            <p className="text-xs text-dark-300 leading-relaxed">{reason}</p>
          </div>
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
