import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, User, Calendar, Clock } from 'lucide-react';
import { reconciliationAPI } from '../api/api';
import { showErrorToast } from '../utils/errorHandler';
import { emitDashboardRefresh } from '../utils/dashboardRefresh';
import { useAuth } from '../contexts/AuthContext';
import LoadingSpinner from '../components/LoadingSpinner';
import RiskBadge from '../components/RiskBadge';
import RiskFactorsPanel from '../components/RiskFactorsPanel';
import DDIAlertCard from '../components/DDIAlertCard';
import DuplicateAlertCard from '../components/DuplicateAlertCard';
import MedicationChangeCard from '../components/MedicationChangeCard';
import AlertOverrideModal from '../components/AlertOverrideModal';
import PharmacistDDIPanel from '../components/PharmacistDDIPanel';
import DoctorDDIPanel from '../components/DoctorDDIPanel';

export default function PatientDetail() {
  const { subjectId, hadmId } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [showOverrideModal, setShowOverrideModal] = useState(false);
  const [showDDI, setShowDDI] = useState(false);
  const [reconciliationUpdated, setReconciliationUpdated] = useState(false);
  const ddiSectionRef = useRef(null);

  // Lazy-load DDI section when it scrolls into view
  useEffect(() => {
    if (!ddiSectionRef.current) return;
    const observer = new IntersectionObserver(
      ([entry]) => { if (entry.isIntersecting) setShowDDI(true); },
      { rootMargin: '200px' }
    );
    observer.observe(ddiSectionRef.current);
    return () => observer.disconnect();
  }, [data]);

  useEffect(() => {
    if (subjectId && hadmId) {
      fetchReconciliation();
    }
  }, [subjectId, hadmId]);

  const fetchReconciliation = async () => {
    setLoading(true);
    try {
      const response = await reconciliationAPI.getReconciliation(subjectId, hadmId);
      setData(response.data);
      // 🔹 Emit event to refresh dashboards (pharmacist + doctor dashboards listening for this)
      emitDashboardRefresh('patient-reconciliation-complete');
    } catch (error) {
      console.error('Failed to fetch reconciliation:', error);
      showErrorToast(error, 'Failed to load patient data');
    } finally {
      setLoading(false);
    }
  };

  const handleReconciliationUpdate = async (source) => {
    setReconciliationUpdated(true);
    await fetchReconciliation();
    emitDashboardRefresh(source || 'reconciliation-updated');
  };

  const handleOverrideClick = (alert) => {
    setSelectedAlert(alert);
    setShowOverrideModal(true);
  };

  const handleOverrideSuccess = () => {
    handleReconciliationUpdate('reconciliation-override');
  };

  const canOverride = user?.role === 'doctor' || user?.role === 'pharmacist';

  if (loading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <LoadingSpinner size="lg" message="Loading patient data..." />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="text-center py-12">
        <p className="text-dark-400">No data found for this patient</p>
        <button onClick={() => navigate(-1)} className="btn-secondary mt-4">
          Go Back
        </button>
      </div>
    );
  }

  const totalAlerts = (data.ddi_alerts?.length || 0) +
    (data.duplicate_alerts?.length || 0) +
    (data.therapeutic_duplication_alerts?.length || 0);
  const ddiAlerts = data.ddi_alerts || [];
  const readmissionRisk = data.readmission_risk;
  const readmissionPercent = readmissionRisk?.readmission_probability !== undefined &&
    readmissionRisk?.readmission_probability !== null
    ? Math.round(readmissionRisk.readmission_probability * 100)
    : null;

  return (
    <div className="space-y-6">
      {/* Back Button */}
      <button
        onClick={() => {
          if (reconciliationUpdated && (user?.role === 'doctor' || user?.role === 'pharmacist')) {
            emitDashboardRefresh('reconciliation-complete');
          }
          navigate(-1);
        }}
        className="flex items-center space-x-2 text-dark-300 hover:text-white transition-colors"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back to Dashboard</span>
      </button>

      {/* Patient Header */}
      <div className="card p-6">
        <div className="flex items-start justify-between">
          <div className="flex items-start space-x-4">
            <div className="w-16 h-16 bg-primary-500/10 rounded-full flex items-center justify-center">
              <User className="w-8 h-8 text-primary-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white mb-2">
                Patient Reconciliation
              </h1>
              <div className="space-y-1 text-sm">
                <div className="flex items-center space-x-2 text-dark-300">
                  <User className="w-4 h-4" />
                  <span>Subject ID: <span className="text-white font-medium">{data.subject_id}</span></span>
                </div>
                <div className="flex items-center space-x-2 text-dark-300">
                  <Calendar className="w-4 h-4" />
                  <span>Current Admission: <span className="text-white font-medium">{data.current_hadm_id}</span></span>
                </div>
                {data.previous_hadm_id && (
                  <div className="flex items-center space-x-2 text-dark-300">
                    <Clock className="w-4 h-4" />
                    <span>Previous Admission: <span className="text-white font-medium">{data.previous_hadm_id}</span></span>
                  </div>
                )}
              </div>
            </div>
          </div>
          <div className="text-right">
            <RiskBadge
              level={data.risk?.level}
              score={data.risk?.score}
              factors={data.risk?.factors}
              size="lg"
            />
            <p className="text-xs text-dark-400 mt-2">
              {totalAlerts} active alert{totalAlerts !== 1 ? 's' : ''}
            </p>
          </div>
        </div>

        {/* Risk Factors */}
        <RiskFactorsPanel factors={data.risk?.factors} />

        {/* Readmission Risk */}
        <div className="mt-4 pt-4 border-t border-dark-700">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white">Readmission Risk</h2>
            {readmissionRisk ? (
              <RiskBadge
                level={readmissionRisk.risk_level}
                scoreLabel={readmissionPercent !== null ? `${readmissionPercent}%` : undefined}
                factors={readmissionRisk.risk_factors}
                size="md"
              />
            ) : (
              <span className="text-sm text-dark-400">Not available</span>
            )}
          </div>
          <RiskFactorsPanel
            factors={readmissionRisk?.risk_factors}
            title="Factors of Readmission"
            showOtherFactorsTitle={false}
          />
        </div>
      </div>

      {/* Medication Changes */}
      <MedicationChangeCard
        changes={data.changes || { started: [], stopped: [], continued: [] }}
      />

      {/* Simple Duplicate Alerts */}
      {data.duplicate_alerts && data.duplicate_alerts.length > 0 && (
        <div>
          <h2 className="text-xl font-semibold text-white mb-4">
            Duplicate Medication Alerts ({data.duplicate_alerts.length})
          </h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {data.duplicate_alerts.map((alert, index) => (
              <DuplicateAlertCard
                key={index}
                alert={alert}
                canOverride={false}
              />
            ))}
          </div>
        </div>
      )}

      {/* Therapeutic Duplication Alerts */}
      {data.therapeutic_duplication_alerts && data.therapeutic_duplication_alerts.length > 0 && (
        <div>
          <h2 className="text-xl font-semibold text-white mb-4">
            Therapeutic Duplication Alerts ({data.therapeutic_duplication_alerts.length})
          </h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {data.therapeutic_duplication_alerts.map((alert, index) => (
              <DuplicateAlertCard
                key={index}
                alert={alert}
                canOverride={false}
              />
            ))}
          </div>
        </div>
      )}

      {/* Reconciled Medications List */}
      {data.reconciled_medications && data.reconciled_medications.length > 0 && (
        <div className="card p-6">
          <h2 className="text-xl font-semibold text-white mb-4">
            Final Cleaned Medication List ({data.reconciled_medications.length})
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {data.reconciled_medications.map((med, index) => {
              const isFlagged = data.flagged_drugs?.some(
                (drug) => drug.drug_name.toLowerCase() === med.toLowerCase()
              );
              const flaggedInteractions = data.flagged_drugs?.filter(
                (drug) => drug.drug_name.toLowerCase() === med.toLowerCase()
              ) || [];

              return (
                <div
                  key={index}
                  className={`p-3 rounded-lg border text-sm text-white ${
                    isFlagged
                      ? 'bg-yellow-900/30 border-yellow-600/50'
                      : 'bg-dark-900/50 border-dark-700'
                  }`}
                  title={
                    isFlagged
                      ? `Flagged due to DDI: ${flaggedInteractions
                          .map((d) => `${d.interacting_drug} (${d.reason})`)
                          .join(', ')}`
                      : ''
                  }
                >
                  {isFlagged && <span className="text-yellow-400 font-bold mr-1">★</span>}
                  {med}
                </div>
              );
            })}
          </div>

          {/* Flagged Drugs Summary */}
          {data.flagged_drugs && data.flagged_drugs.length > 0 && (
            <div className="mt-6 pt-4 border-t border-dark-600">
              <h3 className="text-sm font-semibold text-yellow-400 mb-3">
                ★ Flagged Due to Accepted Drug Interactions
              </h3>
              <div className="space-y-2">
                {data.flagged_drugs.map((drug, index) => (
                  <div
                    key={index}
                    className="text-sm text-dark-300 bg-dark-900/50 p-2 rounded border border-dark-700"
                  >
                    <span className="text-yellow-400 font-semibold">{drug.drug_name}</span>
                    {' → '} 
                    <span className="text-dark-200">{drug.interacting_drug}</span>
                    <span className="text-dark-400 text-xs ml-2">({drug.reason})</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* DDI Alerts - Lazy loaded when scrolled into view */}
      <div ref={ddiSectionRef}>
        {showDDI ? (
          user?.role === 'pharmacist' || user?.role === 'admin' ? (
            <PharmacistDDIPanel
              subjectId={parseInt(subjectId)}
              hadmId={parseInt(hadmId)}
              onEscalationSuccess={() => handleReconciliationUpdate('reconciliation-escalate')}
            />
          ) : user?.role === 'doctor' ? (
            <DoctorDDIPanel
              subjectId={parseInt(subjectId)}
              hadmId={parseInt(hadmId)}
              onOverrideSuccess={() => handleReconciliationUpdate('reconciliation-review')}
            />
          ) : null
        ) : (
          <div className="card p-8 text-center">
            <p className="text-dark-400 text-sm animate-pulse">Loading DDI alerts…</p>
          </div>
        )}
      </div>

      {/* Legacy DDI Display (fallback for backward compatibility) */}
      {(user?.role === 'patient' || user?.role === undefined) && ddiAlerts.length > 0 && (
        <div>
          <h2 className="text-xl font-semibold text-white mb-4">
            Drug-Drug Interaction Alerts ({ddiAlerts.length})
          </h2>
          {ddiAlerts.length > 0 ? (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {ddiAlerts.map((alert, index) => (
                <DDIAlertCard
                  key={index}
                  alert={alert}
                  onOverride={canOverride ? handleOverrideClick : undefined}
                  canOverride={canOverride}
                />
              ))}
            </div>
          ) : (
            <div className="card p-4">
              <p className="text-dark-400 text-sm">
                No drug-drug interaction alerts for this admission.
              </p>
            </div>
          )}
        </div>
      )}

      {/* No Alerts Message */}
      {totalAlerts === 0 && (
        <div className="card p-12 text-center">
          <div className="w-16 h-16 bg-green-500/10 rounded-full flex items-center justify-center mx-auto mb-4">
            <span className="text-3xl">✓</span>
          </div>
          <h3 className="text-xl font-semibold text-white mb-2">No Alerts</h3>
          <p className="text-dark-400">
            This patient has no active medication alerts.
          </p>
        </div>
      )}

      {/* Override Modal */}
      {canOverride && (
        <AlertOverrideModal
          isOpen={showOverrideModal}
          onClose={() => setShowOverrideModal(false)}
          alert={selectedAlert}
          subjectId={parseInt(subjectId)}
          hadmId={parseInt(hadmId)}
          onSuccess={handleOverrideSuccess}
        />
      )}
    </div>
  );
}
