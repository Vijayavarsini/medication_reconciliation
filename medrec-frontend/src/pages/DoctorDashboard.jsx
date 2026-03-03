import { useState, useEffect, useMemo, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { TrendingUp, Users, AlertTriangle, ChevronLeft, ChevronRight, Bell } from 'lucide-react';
import { dashboardAPI, ddiAlertsAPI } from '../api/api';
import { showErrorToast } from '../utils/errorHandler';
import { DashboardSkeleton } from '../components/SkeletonLoader';
import RiskBadge from '../components/RiskBadge';
import { subscribeDashboardRefresh } from '../utils/dashboardRefresh';

const PAGE_SIZE = 10;

const formatReadmissionPercent = (readmissionRisk) => {
  if (!readmissionRisk) return null;
  const probability = readmissionRisk.readmission_probability;
  if (probability === undefined || probability === null) return null;
  return `${Math.round(probability * 100)}%`;
};

export default function DoctorDashboard() {
  const [highRiskPatients, setHighRiskPatients] = useState([]);
  const [pendingEscalations, setPendingEscalations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [currentPage, setCurrentPage] = useState(1);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [expandedRows, setExpandedRows] = useState(() => new Set());
  const navigate = useNavigate();

  // Define fetchDashboardData BEFORE useEffect hooks that use it
  const fetchDashboardData = useCallback(async ({ silent = false } = {}) => {
    if (!silent) {
      setLoading(true);
    }
    try {
      const [riskResponse, escalationResponse] = await Promise.all([
        dashboardAPI.getHighRiskPatients({ refresh: true }),
        ddiAlertsAPI.getMyEscalations(),
      ]);

      setHighRiskPatients(riskResponse.data || []);
      setPendingEscalations(escalationResponse?.data?.notifications || []);
      setLastUpdated(new Date());
    } catch (error) {
      console.error('Failed to load doctor dashboard data:', error);
      if (!silent) {
        showErrorToast(error, 'Failed to load doctor dashboard');
      }
    } finally {
      if (!silent) {
        setLoading(false);
      }
    }
  }, []);

  // Initial load
  useEffect(() => {
    fetchDashboardData();
  }, [fetchDashboardData]);

  // Auto-refresh polling + event listeners
  useEffect(() => {
    const onFocus = () => fetchDashboardData({ silent: true });
    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        fetchDashboardData({ silent: true });
      }
    };

    // Poll every 5 seconds for faster updates after reconciliation
    const intervalId = setInterval(() => {
      fetchDashboardData({ silent: true });
    }, 5000);

    // Subscribe to dashboard refresh events (emitted when reconciliation completes)
    const unsubscribeDashboardRefresh = subscribeDashboardRefresh(() => {
      fetchDashboardData({ silent: true });
    });

    window.addEventListener('focus', onFocus);
    document.addEventListener('visibilitychange', onVisibilityChange);

    return () => {
      clearInterval(intervalId);
      unsubscribeDashboardRefresh();
      window.removeEventListener('focus', onFocus);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [fetchDashboardData]);

  const handlePatientClick = (patient) => {
    navigate(`/patient/${patient.subject_id}/${patient.hadm_id}`);
  };

  const handleEscalationClick = (notification) => {
    navigate(`/patient/${notification.subject_id}/${notification.hadm_id}`);
  };

  // ── Pagination logic ────────────────────────────────────────────
  const totalPages = Math.max(1, Math.ceil(highRiskPatients.length / PAGE_SIZE));

  const paginatedPatients = useMemo(() => {
    const start = (currentPage - 1) * PAGE_SIZE;
    return highRiskPatients.slice(start, start + PAGE_SIZE);
  }, [highRiskPatients, currentPage]);

  const totalDDI = useMemo(
    () => highRiskPatients.reduce((sum, p) => sum + (p.ddi_count || 0), 0),
    [highRiskPatients],
  );

  const reviewedCount = useMemo(
    () => highRiskPatients.filter((p) => p.reviewed).length,
    [highRiskPatients],
  );

  const toggleRow = (rowKey) => {
    setExpandedRows((prev) => {
      const next = new Set(prev);
      if (next.has(rowKey)) {
        next.delete(rowKey);
      } else {
        next.add(rowKey);
      }
      return next;
    });
  };

  const renderListPreview = (items, max = 6) => {
    if (!items || items.length === 0) {
      return <span className="text-xs text-dark-500">None</span>;
    }
    const preview = items.slice(0, max);
    const suffix = items.length > max ? ` +${items.length - max} more` : '';
    return (
      <span className="text-xs text-dark-200">
        {preview.join(', ')}{suffix}
      </span>
    );
  };

  const renderListFull = (items) => {
    if (!items || items.length === 0) {
      return <span className="text-xs text-dark-500">None</span>;
    }
    return (
      <span className="text-xs text-dark-200">
        {items.join(', ')}
      </span>
    );
  };

  // ── Skeleton while loading ──────────────────────────────────────
  if (loading) {
    return <DashboardSkeleton />;
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="card p-5 sm:p-6">
        <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2">Doctor Dashboard</h1>
        <p className="text-dark-300">
          Review high-risk patients for medication reconciliation
        </p>
        {lastUpdated && (
          <p className="text-dark-400 text-xs mt-3">
            Last updated: {lastUpdated.toLocaleTimeString()}
          </p>
        )}
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="card p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-dark-400 text-sm mb-1">High-Risk Patients</p>
              <p className="text-3xl font-bold text-white tracking-tight">
                {highRiskPatients.length}
              </p>
            </div>
            <div className="w-12 h-12 bg-red-500/10 rounded-xl flex items-center justify-center border border-red-500/20">
              <AlertTriangle className="w-6 h-6 text-red-400" />
            </div>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-dark-400 text-sm mb-1">Total DDI Alerts</p>
              <p className="text-3xl font-bold text-white tracking-tight">
                {totalDDI}
              </p>
            </div>
            <div className="w-12 h-12 bg-amber-500/10 rounded-xl flex items-center justify-center border border-amber-500/20">
              <TrendingUp className="w-6 h-6 text-amber-400" />
            </div>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-dark-400 text-sm mb-1">Patients Reviewed</p>
              <p className="text-3xl font-bold text-white tracking-tight">
                {reviewedCount}
              </p>
            </div>
            <div className="w-12 h-12 bg-primary-500/10 rounded-xl flex items-center justify-center border border-primary-500/20">
              <Users className="w-6 h-6 text-primary-400" />
            </div>
          </div>
        </div>
      </div>

      {/* Pending Escalations */}
      <div className="card">
        <div className="p-5 sm:p-6 border-b border-dark-700">
          <h2 className="text-xl font-semibold text-white flex items-center space-x-2">
            <Bell className="w-5 h-5 text-red-400" />
            <span>Pending DDI Escalations</span>
          </h2>
          <p className="text-sm text-dark-400 mt-1">
            Escalated interactions requiring your review
          </p>
        </div>

        <div className="overflow-x-auto">
          {pendingEscalations.length === 0 ? (
            <div className="p-12 text-center">
              <Bell className="w-12 h-12 text-dark-600 mx-auto mb-4" />
              <p className="text-dark-400">No pending escalations</p>
            </div>
          ) : (
            <table className="w-full">
              <thead className="bg-dark-900/60">
                <tr>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Subject ID
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Admission ID
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Drug Pair
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Severity
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-dark-700">
                {pendingEscalations.map((notification) => (
                  <tr
                    key={notification.notification_id}
                    className="table-row"
                    onClick={() => handleEscalationClick(notification)}
                  >
                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-white">
                      {notification.subject_id}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-dark-300">
                      {notification.hadm_id}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-dark-200">
                      {notification.drug_a} + {notification.drug_b}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${
                        notification.severity === 'HIGH'
                          ? 'bg-red-500/10 text-red-400 border-red-500/20'
                          : notification.severity === 'MEDIUM'
                            ? 'bg-amber-500/10 text-amber-400 border-amber-500/20'
                            : 'bg-blue-500/10 text-blue-400 border-blue-500/20'
                      }`}>
                        {notification.severity}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleEscalationClick(notification);
                        }}
                        className="text-primary-400 hover:text-primary-300 text-sm font-medium"
                      >
                        Review →
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* High-Risk Patients Table */}
      <div className="card">
        <div className="p-5 sm:p-6 border-b border-dark-700">
          <h2 className="text-xl font-semibold text-white flex items-center space-x-2">
            <AlertTriangle className="w-5 h-5 text-red-400" />
            <span>High-Risk Patients</span>
          </h2>
          <p className="text-sm text-dark-400 mt-1">
            Patients requiring immediate attention
          </p>
        </div>

        <div className="overflow-x-auto">
          {highRiskPatients.length === 0 ? (
            <div className="p-12 text-center">
              <Users className="w-12 h-12 text-dark-600 mx-auto mb-4" />
              <p className="text-dark-400">No high-risk patients found</p>
            </div>
          ) : (
            <>
              <table className="w-full">
                <thead className="bg-dark-900/60">
                  <tr>
                    <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                      Subject ID
                    </th>
                    <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                      Admission ID
                    </th>
                    <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                      Risk Score
                    </th>
                    <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                      Readmission Risk
                    </th>
                    <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                      Reconciled Details
                    </th>
                    <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                      DDI Count
                    </th>
                    <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                      Action
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-dark-700">
                  {paginatedPatients.map((patient) => {
                    const rowKey = `${patient.subject_id}-${patient.hadm_id}`;
                    const isExpanded = expandedRows.has(rowKey);
                    const changes = patient.changes || {};
                    const started = changes.started || [];
                    const stopped = changes.stopped || [];
                    const continued = changes.continued || [];
                    const readmissionFactors = patient.readmission_risk?.risk_factors || [];

                    return [
                      (
                        <tr
                          key={rowKey}
                          className="table-row"
                          onClick={() => handlePatientClick(patient)}
                        >
                          <td className="px-6 py-4 whitespace-nowrap">
                            <span className="text-sm font-medium text-white">
                              {patient.subject_id}
                            </span>
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            <span className="text-sm text-dark-300">
                              {patient.hadm_id}
                            </span>
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            <RiskBadge
                              level={patient.risk_score >= 7 ? 'High' : patient.risk_score >= 4 ? 'Medium' : 'Low'}
                              score={patient.risk_score}
                              size="sm"
                            />
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            {patient.readmission_risk ? (
                              <RiskBadge
                                level={patient.readmission_risk.risk_level}
                                scoreLabel={formatReadmissionPercent(patient.readmission_risk)}
                                factors={patient.readmission_risk.risk_factors}
                                size="sm"
                              />
                            ) : (
                              <span className="text-xs text-dark-500">—</span>
                            )}
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                toggleRow(rowKey);
                              }}
                              className="text-xs text-primary-400 hover:text-primary-300 font-medium"
                            >
                              {isExpanded ? 'Hide details' : 'Show details'}
                            </button>
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">
                              {patient.ddi_count || 0} alerts
                            </span>
                          </td>
                          <td className="px-6 py-4 whitespace-nowrap">
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                handlePatientClick(patient);
                              }}
                              className="text-primary-400 hover:text-primary-300 text-sm font-medium"
                            >
                              View Details →
                            </button>
                          </td>
                        </tr>
                      ),
                      isExpanded ? (
                        <tr key={`${rowKey}-details`} className="bg-dark-900/40">
                          <td colSpan={7} className="px-6 py-4">
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                              <div>
                                <p className="text-xs uppercase tracking-wider text-dark-400 mb-2">
                                  Reconciled Medications ({patient.reconciled_medications?.length || 0})
                                </p>
                                {renderListPreview(patient.reconciled_medications)}
                              </div>
                              <div>
                                <p className="text-xs uppercase tracking-wider text-dark-400 mb-2">Changes</p>
                                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                                  <div>
                                    <p className="text-xs text-green-400">Started ({started.length})</p>
                                    {renderListPreview(started, 4)}
                                  </div>
                                  <div>
                                    <p className="text-xs text-red-400">Stopped ({stopped.length})</p>
                                    {renderListPreview(stopped, 4)}
                                  </div>
                                  <div>
                                    <p className="text-xs text-blue-400">Continued ({continued.length})</p>
                                    {renderListPreview(continued, 4)}
                                  </div>
                                </div>
                              </div>
                            </div>
                            <div className="mt-4">
                              <p className="text-xs uppercase tracking-wider text-dark-400 mb-2">
                                Factors of Readmission ({readmissionFactors.length})
                              </p>
                              {renderListFull(readmissionFactors)}
                            </div>
                          </td>
                        </tr>
                      ) : null,
                    ];
                  })}
                </tbody>
              </table>

              {/* Pagination Controls */}
              {totalPages > 1 && (
                <div className="flex items-center justify-between px-6 py-4 border-t border-dark-700">
                  <p className="text-sm text-dark-400">
                    Showing {(currentPage - 1) * PAGE_SIZE + 1}–
                    {Math.min(currentPage * PAGE_SIZE, highRiskPatients.length)} of{' '}
                    {highRiskPatients.length} patients
                  </p>
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                      disabled={currentPage === 1}
                      className="p-2 rounded-lg text-dark-300 hover:text-white hover:bg-dark-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                    >
                      <ChevronLeft className="w-4 h-4" />
                    </button>
                    <span className="text-sm text-dark-300">
                      Page {currentPage} of {totalPages}
                    </span>
                    <button
                      onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                      disabled={currentPage === totalPages}
                      className="p-2 rounded-lg text-dark-300 hover:text-white hover:bg-dark-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                    >
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
