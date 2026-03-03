import React, { useState, useEffect } from 'react';
import { AlertTriangle, Send, Eye, EyeOff, Loader } from 'lucide-react';
import { ddiAlertsAPI } from '../api/api';
import { showErrorToast, showSuccessToast } from '../utils/errorHandler';
import { emitDashboardRefresh } from '../utils/dashboardRefresh';
import '../styles/DDIPanel.css';

const formatLocalDateTime = (value, fallback = 'Unknown date/time') => {
  if (!value) {
    return fallback;
  }

  const normalized =
    typeof value === 'string' && !/([zZ]|[+-]\d{2}:?\d{2})$/.test(value.trim())
      ? `${value.trim()}Z`
      : value;

  const parsed = new Date(normalized);
  return Number.isNaN(parsed.getTime()) ? fallback : parsed.toLocaleString();
};

/**
 * Pharmacist DDI Panel
 * Displays all detected DDIs for review and escalation
 */
export default function PharmacistDDIPanel({ subjectId, hadmId, onEscalationSuccess }) {
  const [alerts, setAlerts] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [selectedDoctor, setSelectedDoctor] = useState('');
  const [escalationReason, setEscalationReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [expandedAlerts, setExpandedAlerts] = useState(new Set());

  useEffect(() => {
    fetchAlerts();
    fetchDoctors();
  }, [subjectId, hadmId]);

  const fetchAlerts = async () => {
    setLoading(true);
    try {
      const response = await ddiAlertsAPI.getPharmacistAlerts(subjectId, hadmId);
      const data = Array.isArray(response?.data) ? response.data : [];
      setAlerts(data);
      setError(null);
    } catch (err) {
      console.error('Error fetching DDI alerts:', err);
      showErrorToast(err, 'Failed to load DDI alerts');
      setError('Failed to load alerts');
    } finally {
      setLoading(false);
    }
  };

  const fetchDoctors = async () => {
    try {
      const response = await ddiAlertsAPI.getDoctors();
      const doctorList = Array.isArray(response?.data) ? response.data : [];
      setDoctors(doctorList);
      if (doctorList.length > 0) {
        setSelectedDoctor(doctorList[0].doctor_id || doctorList[0].username || '');
      }
    } catch (err) {
      console.error('Error fetching doctors:', err);
    }
  };

  const toggleExpandAlert = (alertId) => {
    setExpandedAlerts(prev => {
      const newSet = new Set(prev);
      if (newSet.has(alertId)) {
        newSet.delete(alertId);
      } else {
        newSet.add(alertId);
      }
      return newSet;
    });
  };

  const handleEscalateClick = (alert) => {
    setSelectedAlert(alert);
    setEscalationReason('');
  };

  const handleEscalate = async () => {
    if (!selectedAlert) {
      showErrorToast(new Error('No alert selected'), 'Please select an alert to escalate');
      return;
    }
    if (!selectedDoctor) {
      showErrorToast(new Error('No doctor selected'), 'Please select a doctor to escalate to');
      return;
    }

    setSubmitting(true);
    try {
      const response = await ddiAlertsAPI.escalate(selectedAlert.alert_id, selectedDoctor, escalationReason);
      
      showSuccessToast('DDI escalated to doctor for review');
      setSelectedAlert(null);
      setEscalationReason('');
      
      // Update alert status in UI
      const escalatedAt = response?.data?.escalated_at || new Date().toISOString();
      setAlerts(prevAlerts =>
        prevAlerts.map(a =>
          a.alert_id === selectedAlert.alert_id
            ? {
                ...a,
                status: 'escalated',
                is_escalated: true,
                escalation_count: (a.escalation_count || 0) + 1,
                last_escalated_at: escalatedAt,
              }
            : a
        )
      );
      
      if (onEscalationSuccess) {
        onEscalationSuccess();
      }

      emitDashboardRefresh('pharmacist-escalate');
    } catch (err) {
      console.error('Error escalating DDI:', err);
      showErrorToast(err, 'Failed to escalate DDI');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="ddi-panel loading">
        <Loader className="spinner" />
        <span>Loading DDI alerts...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="ddi-panel error">
        <AlertTriangle className="error-icon" />
        <p>{error}</p>
        <button onClick={fetchAlerts} className="btn btn-secondary">
          Retry
        </button>
      </div>
    );
  }

  if (!alerts || alerts.length === 0) {
    return (
      <div className="ddi-panel empty">
        <p>✓ No DDI alerts detected for this admission</p>
      </div>
    );
  }

  const escalatedCount = alerts.filter(a => a.is_escalated).length;
  const pendingCount = alerts.filter(a => !a.is_escalated).length;

  return (
    <div className="ddi-panel pharmacist">
      <div className="panel-header">
        <div className="header-title">
          <AlertTriangle className="header-icon" />
          <h3>DDI Alerts (Pharmacist Review)</h3>
        </div>
        <div className="alert-stats">
          <span className="stat-badge detected">Detected: {alerts.length}</span>
          <span className="stat-badge escalated">Escalated: {escalatedCount}</span>
          <span className="stat-badge pending">Pending: {pendingCount}</span>
        </div>
      </div>

      <div className="ddi-alerts-table">
        <table>
          <thead>
            <tr>
              <th>Drug Pair</th>
              <th>Severity</th>
              <th>Source</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {alerts.map((alert) => (
              <React.Fragment key={alert.alert_id}>
                <tr className={`alert-row ${alert.status}`}>
                  <td className="drug-pair">
                    <strong>{alert.drug_a}</strong>
                    {' + '}
                    <strong>{alert.drug_b}</strong>
                  </td>
                  <td>
                    <span className={`severity-badge ${alert.severity.toLowerCase()}`}>
                      {alert.severity}
                    </span>
                  </td>
                  <td>{alert.source}</td>
                  <td>
                    <span className={`status-badge ${alert.status.toLowerCase()}`}>
                      {alert.status}
                    </span>
                  </td>
                  <td className="actions">
                    <button
                      className="btn btn-icon"
                      onClick={() => toggleExpandAlert(alert.alert_id)}
                      title="Toggle details"
                    >
                      {expandedAlerts.has(alert.alert_id) ? (
                        <EyeOff size={16} />
                      ) : (
                        <Eye size={16} />
                      )}
                    </button>
                    {alert.status === 'detected' && (
                      <button
                        className="btn btn-primary btn-sm"
                        onClick={() => handleEscalateClick(alert)}
                        title="Escalate to doctor"
                      >
                        <Send size={14} /> Escalate
                      </button>
                    )}
                  </td>
                </tr>
                {expandedAlerts.has(alert.alert_id) && (
                  <tr className="alert-details">
                    <td colSpan="5">
                      <div className="details-content">
                        <div className="detail-item">
                          <strong>Evidence:</strong>
                          <p>{alert.evidence || 'No additional details available'}</p>
                        </div>
                        {alert.escalation_count > 0 && (
                          <div className="detail-item">
                            <strong>Escalation History:</strong>
                            <p>
                              Escalated {alert.escalation_count} time{alert.escalation_count !== 1 ? 's' : ''}
                              {alert.last_escalated_at && ` - Last: ${formatLocalDateTime(alert.last_escalated_at)}`}
                            </p>
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>

      {/* Escalation Modal */}
      {selectedAlert && (
        <div className="modal-overlay" onClick={() => setSelectedAlert(null)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Escalate DDI to Doctor</h2>
              <button
                className="btn-close"
                onClick={() => setSelectedAlert(null)}
              >
                ×
              </button>
            </div>

            <div className="modal-body">
              <div className="alert-summary">
                <p>
                  <strong>Drug Interaction:</strong> {selectedAlert.drug_a} + {selectedAlert.drug_b}
                </p>
                <p>
                  <strong>Severity:</strong>{' '}
                  <span className={`severity-badge ${selectedAlert.severity.toLowerCase()}`}>
                    {selectedAlert.severity}
                  </span>
                </p>
                <p>
                  <strong>Evidence:</strong> {selectedAlert.evidence}
                </p>
              </div>

              <div className="form-group">
                <label>
                  Select Doctor <span className="required">*</span>
                </label>
                <select
                  value={selectedDoctor}
                  onChange={(e) => setSelectedDoctor(e.target.value)}
                  className="form-input"
                >
                  <option value="">-- Choose a doctor --</option>
                  {doctors.map((doctor) => (
                    <option
                      key={doctor.doctor_id || doctor.username}
                      value={doctor.doctor_id || doctor.username}
                    >
                      {doctor.username}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label>
                  Escalation Reason <span className="optional">(optional)</span>
                </label>
                <textarea
                  value={escalationReason}
                  onChange={(e) => setEscalationReason(e.target.value)}
                  placeholder="Explain why this DDI needs doctor review (optional)..."
                  rows="5"
                  className="form-input"
                />
                <small>{escalationReason.length}/500 characters</small>
              </div>
            </div>

            <div className="modal-footer">
              <button
                className="btn btn-secondary"
                onClick={() => setSelectedAlert(null)}
                disabled={submitting}
              >
                Cancel
              </button>
              <button
                className="btn btn-primary"
                onClick={handleEscalate}
                disabled={submitting}
              >
                {submitting ? (
                  <>
                    <Loader size={16} className="spinner-small" /> Escalating...
                  </>
                ) : (
                  <>
                    <Send size={16} /> Escalate to Doctor
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
