import React, { useState, useEffect } from 'react';
import { AlertTriangle, Check, Edit2, Loader } from 'lucide-react';
import { ddiAlertsAPI } from '../api/api';
import { showErrorToast, showSuccessToast } from '../utils/errorHandler';
import AlertOverrideModal from './AlertOverrideModal';
import { emitDashboardRefresh, subscribeDashboardRefresh } from '../utils/dashboardRefresh';
import '../styles/DDIPanel.css';

const parseUtcDate = (value) => {
  if (!value) {
    return null;
  }

  if (value instanceof Date) {
    return Number.isNaN(value.getTime()) ? null : value;
  }

  if (typeof value === 'string') {
    const trimmed = value.trim();
    if (!trimmed) {
      return null;
    }

    const hasTimezone = /([zZ]|[+-]\d{2}:?\d{2})$/.test(trimmed);
    const normalized = hasTimezone ? trimmed : `${trimmed}Z`;
    const parsed = new Date(normalized);
    return Number.isNaN(parsed.getTime()) ? null : parsed;
  }

  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
};

const formatLocalDateTime = (value, fallback = 'Unknown date/time') => {
  const parsed = parseUtcDate(value);
  return parsed ? parsed.toLocaleString() : fallback;
};

/**
 * Doctor DDI Panel
 * Displays only escalated DDIs (notifications from pharmacist)
 */
export default function DoctorDDIPanel({ subjectId, hadmId, onOverrideSuccess }) {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [showOverrideModal, setShowOverrideModal] = useState(false);
  const [acceptingNotificationId, setAcceptingNotificationId] = useState(null);
  const [expandedEvidence, setExpandedEvidence] = useState(new Set());

  useEffect(() => {
    fetchEscalatedAlerts();
  }, [subjectId, hadmId]);

  useEffect(() => {
    const unsubscribeDashboardRefresh = subscribeDashboardRefresh(() => {
      fetchEscalatedAlerts();
    });

    return () => {
      unsubscribeDashboardRefresh();
    };
  }, [subjectId, hadmId]);

  const fetchEscalatedAlerts = async () => {
    setLoading(true);
    try {
      const response = await ddiAlertsAPI.getDoctorAlerts(subjectId, hadmId);
      const data = Array.isArray(response?.data) ? response.data : [];
      setAlerts(data);
      setError(null);
    } catch (err) {
      console.error('Error fetching escalated DDIs:', err);
      showErrorToast(err, 'Failed to load escalated DDI alerts');
      setError('Failed to load alerts');
    } finally {
      setLoading(false);
    }
  };

  const handleOverrideClick = (alert) => {
    setSelectedAlert({
      ...alert,
      drugs: [alert.drug_a, alert.drug_b]
    });
    setShowOverrideModal(true);
  };

  const handleOverrideSuccess = async () => {
    setShowOverrideModal(false);
    setSelectedAlert(null);
    await fetchEscalatedAlerts();
    emitDashboardRefresh('doctor-override');
    if (onOverrideSuccess) {
      onOverrideSuccess();
    }
  };

  const handleAcceptClick = async (alert) => {
    const noteInput = window.prompt('Optional note for this acceptance (leave blank to skip):', '');
    if (noteInput === null) {
      return;
    }

    setAcceptingNotificationId(alert.notification_id);
    try {
      const doctorNote = noteInput.trim() || null;
      await ddiAlertsAPI.acceptEscalated(alert.notification_id, doctorNote);
      showSuccessToast('DDI accepted and marked as reviewed');
      await fetchEscalatedAlerts();
      emitDashboardRefresh('doctor-accept');
      if (onOverrideSuccess) {
        onOverrideSuccess();
      }
    } catch (err) {
      console.error('Error accepting escalated DDI:', err);
      showErrorToast(err, 'Failed to accept escalated DDI');
    } finally {
      setAcceptingNotificationId(null);
    }
  };

  const toggleEvidence = (notificationId) => {
    setExpandedEvidence((prev) => {
      const next = new Set(prev);
      if (next.has(notificationId)) {
        next.delete(notificationId);
      } else {
        next.add(notificationId);
      }
      return next;
    });
  };

  if (loading) {
    return (
      <div className="ddi-panel loading">
        <Loader className="spinner" />
        <span>Loading escalated DDI alerts...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="ddi-panel error">
        <AlertTriangle className="error-icon" />
        <p>{error}</p>
        <button onClick={fetchEscalatedAlerts} className="btn btn-secondary">
          Retry
        </button>
      </div>
    );
  }

  // If no escalated alerts, don't show the panel at all
  if (!alerts || alerts.length === 0) {
    return null;
  }

  const pendingCount = alerts.filter(a => a.action_status === 'pending').length;
  const reviewedCount = alerts.filter(a => a.action_status === 'accepted' || a.action_status === 'reviewed').length;

  return (
    <div className="ddi-panel doctor">
      <div className="panel-header">
        <div className="header-title">
          <AlertTriangle className="header-icon warning" />
          <h3>Escalated DDI Alerts (Pharmacist Review)</h3>
        </div>
        <div className="alert-stats">
          <span className="stat-badge pending">Pending Review: {pendingCount}</span>
          <span className="stat-badge reviewed">Reviewed: {reviewedCount}</span>
        </div>
      </div>

      <div className="escalation-notice">
        <p>
          <strong>ℹ️ Note:</strong> These DDIs have been reviewed and escalated by the pharmacist for your consideration.
        </p>
      </div>

      <div className="ddi-alerts-list">
        {alerts.map((alert) => {
          const escalatedAtLabel = formatLocalDateTime(alert.escalated_at);
          const reviewedAtLabel = alert.reviewed_at ? formatLocalDateTime(alert.reviewed_at, null) : null;
          const overriddenAtLabel = alert.overridden_at ? formatLocalDateTime(alert.overridden_at, null) : null;
          const summaryEvidence = alert.evidence_summary || alert.evidence || 'See pharmacist notes below';
          const fullEvidence = alert.evidence_full || summaryEvidence;
          const isExpanded = expandedEvidence.has(alert.notification_id);
          const evidenceText = isExpanded ? fullEvidence : summaryEvidence;
          const canToggleEvidence = Boolean(fullEvidence) && fullEvidence !== summaryEvidence;

          const latestActionLabel =
            alert.action_status === 'overridden'
              ? overriddenAtLabel
              : reviewedAtLabel;

          const latestActionTitle =
            alert.action_status === 'overridden'
              ? 'Overridden on'
              : 'Reviewed on';

          return (
          <div key={alert.notification_id} className="ddi-alert-card escalated">
            <div className="card-header">
              <div className="drug-info">
                <h4>{alert.drug_a} + {alert.drug_b}</h4>
                <div className="metadata">
                  <span className={`severity-badge ${alert.severity?.toLowerCase()}`}>
                    {alert.severity}
                  </span>
                  <span className="source-badge">{alert.source}</span>
                  <span className={`status-badge ${alert.action_status?.toLowerCase()}`}>
                    {alert.action_status}
                  </span>
                </div>
              </div>
            </div>

            <div className="card-body">
              <div className="evidence">
                <strong>Interaction Evidence:</strong>
                <p>{evidenceText}</p>
                {canToggleEvidence && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => toggleEvidence(alert.notification_id)}
                  >
                    {isExpanded ? 'Show Summary' : 'Show Full OpenFDA Detail'}
                  </button>
                )}
              </div>

              <div className="pharmacist-note">
                <strong>📋 Pharmacist's Escalation Note:</strong>
                <p className="note-content">{alert.escalation_reason}</p>
                <small>
                  Escalated by {alert.escalated_by} on{' '}
                  {escalatedAtLabel}
                </small>
                {latestActionLabel && (
                  <small>
                    {' · '}
                    {latestActionTitle} {latestActionLabel}
                  </small>
                )}
              </div>
            </div>

            <div className="card-actions">
              <button
                className="btn btn-secondary"
                onClick={() => handleAcceptClick(alert)}
                disabled={acceptingNotificationId === alert.notification_id || alert.action_status !== 'pending'}
                title="Continue current therapy"
              >
                <Check size={16} /> {acceptingNotificationId === alert.notification_id ? 'Accepting...' : 'Accept'}
              </button>
              <button
                className="btn btn-warning"
                onClick={() => handleOverrideClick(alert)}
                title="Override with clinical justification"
              >
                <Edit2 size={16} /> Override
              </button>
            </div>
          </div>
          );
        })}
      </div>

      {/* Override Modal */}
      {showOverrideModal && selectedAlert && (
        <AlertOverrideModal
          isOpen={showOverrideModal}
          onClose={() => {
            setShowOverrideModal(false);
            setSelectedAlert(null);
          }}
          alert={selectedAlert}
          subjectId={subjectId}
          hadmId={hadmId}
          onSuccess={handleOverrideSuccess}
          isV2={true}
        />
      )}
    </div>
  );
}
