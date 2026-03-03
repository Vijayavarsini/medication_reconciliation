import { useState } from 'react';
import { X, AlertTriangle } from 'lucide-react';
import { alertsAPI } from '../api/api';
import { showErrorToast, showSuccessToast } from '../utils/errorHandler';
import LoadingSpinner from './LoadingSpinner';
import { emitDashboardRefresh } from '../utils/dashboardRefresh';

/**
 * Alert Override Modal
 * Supports both v1 (legacy) and v2 (notification-based) workflows
 * 
 * @param {Object} props
 * @param {boolean} props.isOpen - Modal open state
 * @param {Function} props.onClose - Close modal callback
 * @param {Object} props.alert - Alert data to override
 * @param {number} props.subjectId - Patient subject ID
 * @param {number} props.hadmId - Hospital admission ID
 * @param {Function} [props.onSuccess] - Success callback
 * @param {boolean} [props.isV2=false] - Use v2 workflow (notification-based)
 */
export default function AlertOverrideModal({
  isOpen,
  onClose,
  alert,
  subjectId,
  hadmId,
  onSuccess,
  isV2 = false,
}) {
  const [overrideReason, setOverrideReason] = useState('');
  const [actionTaken, setActionTaken] = useState('');
  const [clinicalJustification, setClinicalJustification] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    // Validation
    if (!overrideReason.trim()) {
      setError('Override reason is required');
      return;
    }
    if (!actionTaken.trim()) {
      setError('Action taken is required');
      return;
    }

    setLoading(true);
    try {
      if (isV2) {
        // v2 workflow: use notification-based override
        const overrideData = {
          notification_id: alert.notification_id,
          override_reason: overrideReason,
          action_taken: actionTaken,
          clinical_justification: clinicalJustification || null,
        };
        await alertsAPI.overrideAlertV2(overrideData);
      } else {
        // v1 legacy workflow
        const overrideData = {
          subject_id: subjectId,
          hadm_id: hadmId,
          drug_a: alert.drug_a || alert.drugs?.[0] || '',
          drug_b: alert.drug_b || alert.drugs?.[1] || '',
          override_reason: overrideReason,
          action_taken: actionTaken,
        };
        await alertsAPI.overrideAlert(overrideData);
      }
      
      showSuccessToast('Alert overridden successfully');
      
      // Reset form
      setOverrideReason('');
      setActionTaken('');
      setClinicalJustification('');
      
      if (onSuccess) {
        onSuccess();
      }

      emitDashboardRefresh('alert-override');
      
      onClose();
    } catch (err) {
      console.error('Override failed:', err);
      showErrorToast(err, 'Failed to override alert');
    } finally {
      setLoading(false);
    }
  };

  const handleClose = () => {
    if (!loading) {
      setOverrideReason('');
      setActionTaken('');
      setClinicalJustification('');
      setError('');
      onClose();
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/70 backdrop-blur-sm"
        onClick={handleClose}
      />

      {/* Modal */}
      <div className="relative bg-dark-800 rounded-lg shadow-xl border border-dark-700 w-full max-w-lg max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-dark-700">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 bg-amber-500/10 rounded-lg flex items-center justify-center">
              <AlertTriangle className="w-5 h-5 text-amber-400" />
            </div>
            <div>
              <h2 className="text-xl font-semibold text-white">Override Alert</h2>
              <p className="text-sm text-dark-400 mt-0.5">
                Provide justification for overriding this alert
              </p>
            </div>
          </div>
          <button
            onClick={handleClose}
            disabled={loading}
            className="p-2 text-dark-400 hover:text-white hover:bg-dark-700 rounded-lg transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Alert Summary */}
        <div className="p-6 bg-dark-900/50 border-b border-dark-700">
          <div className="space-y-2 text-sm">
            {alert.drug_a && alert.drug_b && (
              <>
                <p className="text-dark-400">
                  Drug A: <span className="text-primary-400 font-medium">{alert.drug_a}</span>
                </p>
                <p className="text-dark-400">
                  Drug B: <span className="text-primary-400 font-medium">{alert.drug_b}</span>
                </p>
              </>
            )}
            {alert.therapeutic_class && (
              <p className="text-dark-400">
                Class: <span className="text-primary-400 font-medium">{alert.therapeutic_class}</span>
              </p>
            )}
            {alert.drugs && alert.drugs.length > 0 && (
              <p className="text-dark-400">
                Drugs: <span className="text-primary-400 font-medium">{alert.drugs.join(', ')}</span>
              </p>
            )}
          </div>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {/* Override Reason */}
          <div>
            <label className="label">
              Override Reason <span className="text-red-400">*</span>
            </label>
            <textarea
              value={overrideReason}
              onChange={(e) => setOverrideReason(e.target.value)}
              disabled={loading}
              placeholder="Explain why this alert should be overridden..."
              rows={4}
              className="input-field w-full resize-none"
              required
            />
          </div>

          {/* Action Taken */}
          <div>
            <label className="label">
              Action Taken <span className="text-red-400">*</span>
            </label>
            <select
              value={actionTaken}
              onChange={(e) => setActionTaken(e.target.value)}
              disabled={loading}
              className="input-field w-full"
              required
            >
              <option value="">Select an action...</option>
              <option value="Continued with monitoring">Continued with monitoring</option>
              <option value="Adjusted dosage">Adjusted dosage</option>
              <option value="Changed timing of administration">Changed timing of administration</option>
              <option value="Discontinued one medication">Discontinued one medication</option>
              <option value="Consulted with specialist">Consulted with specialist</option>
              <option value="Patient consent obtained">Patient consent obtained</option>
              <option value="Benefit outweighs risk">Benefit outweighs risk</option>
              <option value="Other clinical judgment">Other clinical judgment</option>
            </select>
          </div>

          {/* Clinical Justification (v2 only) */}
          {isV2 && (
            <div>
              <label className="label">
                Clinical Justification <span className="text-dark-400">(Optional)</span>
              </label>
              <textarea
                value={clinicalJustification}
                onChange={(e) => setClinicalJustification(e.target.value)}
                disabled={loading}
                placeholder="Additional clinical reasoning (e.g., patient allergy history, drug tolerance, recent labs)..."
                rows={3}
                className="input-field w-full resize-none"
              />
            </div>
          )}

          {/* Error Message */}
          {error && (
            <div className="p-3 bg-red-500/10 border border-red-500/20 rounded-lg text-sm text-red-400">
              {error}
            </div>
          )}

          {/* Actions */}
          <div className="flex space-x-3 pt-2">
            <button
              type="button"
              onClick={handleClose}
              disabled={loading}
              className="btn-secondary flex-1"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="btn-primary flex-1 flex items-center justify-center space-x-2"
            >
              {loading ? (
                <>
                  <LoadingSpinner size="sm" />
                  <span>Submitting...</span>
                </>
              ) : (
                <span>Submit Override</span>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
