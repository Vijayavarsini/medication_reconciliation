import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Shield, AlertTriangle, Filter, Users } from 'lucide-react';
import { dashboardAPI } from '../api/api';
import { showErrorToast } from '../utils/errorHandler';
import LoadingSpinner from '../components/LoadingSpinner';
import RiskBadge from '../components/RiskBadge';
import { subscribeDashboardRefresh } from '../utils/dashboardRefresh';

export default function PharmacistDashboard() {
  const formatReadmissionPercent = (readmissionRisk) => {
    if (!readmissionRisk) return null;
    const probability = readmissionRisk.readmission_probability;
    if (probability === undefined || probability === null) return null;
    return `${Math.round(probability * 100)}%`;
  };
  const [highRiskPatients, setHighRiskPatients] = useState([]);
  const [filteredPatients, setFilteredPatients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [riskFilter, setRiskFilter] = useState('all');
  const [lastUpdated, setLastUpdated] = useState(null);  // 🔹 Track last update time
  const [kpis, setKpis] = useState({
    total_alerts: 0,
    patients_with_alerts: 0,
    overrides_today: 0,
  });
  const [expandedRows, setExpandedRows] = useState(() => new Set());
  const navigate = useNavigate();

  const fetchHighRiskPatients = useCallback(async ({ silent = false } = {}) => {
    if (!silent) {
      setLoading(true);
    }

    try {
      const [riskResponse, kpiResponse] = await Promise.all([
        dashboardAPI.getHighRiskPatients({ refresh: true }),
        dashboardAPI.getPharmacistKpis(),
      ]);

      setHighRiskPatients(riskResponse.data || []);
      setKpis({
        total_alerts: kpiResponse?.data?.total_alerts ?? 0,
        patients_with_alerts: kpiResponse?.data?.patients_with_alerts ?? 0,
        overrides_today: kpiResponse?.data?.overrides_today ?? 0,
      });
      setLastUpdated(new Date());  // 🔹 Update timestamp on successful fetch
    } catch (error) {
      console.error('Failed to fetch high-risk patients:', error);
      if (!silent) {
        showErrorToast(error, 'Failed to load alert data');
      }
    } finally {
      if (!silent) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    fetchHighRiskPatients();
  }, [fetchHighRiskPatients]);

  useEffect(() => {
    const onFocus = () => fetchHighRiskPatients({ silent: true });
    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        fetchHighRiskPatients({ silent: true });
      }
    };

    const intervalId = setInterval(() => {
      fetchHighRiskPatients({ silent: true });
    }, 5000);  // Poll every 5 seconds for faster updates after reconciliation

    const unsubscribeDashboardRefresh = subscribeDashboardRefresh(() => {
      fetchHighRiskPatients({ silent: true });
    });

    window.addEventListener('focus', onFocus);
    document.addEventListener('visibilitychange', onVisibilityChange);

    return () => {
      clearInterval(intervalId);
      unsubscribeDashboardRefresh();
      window.removeEventListener('focus', onFocus);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [fetchHighRiskPatients]);

  const applyFilters = useCallback(() => {
    let filtered = [...highRiskPatients];

    if (riskFilter !== 'all') {
      filtered = filtered.filter((patient) => {
        const level = patient.risk_score >= 7 ? 'high' : patient.risk_score >= 4 ? 'medium' : 'low';
        return level === riskFilter;
      });
    }

    setFilteredPatients(filtered);
  }, [riskFilter, highRiskPatients]);

  useEffect(() => {
    applyFilters();
  }, [applyFilters]);

  const handlePatientClick = (patient) => {
    navigate(`/patient/${patient.subject_id}/${patient.hadm_id}`);
  };

  const totalAlerts = kpis.total_alerts ?? highRiskPatients.reduce((sum, p) => sum + (p.ddi_count || 0), 0);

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

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="card p-5 sm:p-6">
        <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2">Pharmacist Dashboard</h1>
        <p className="text-dark-300">
          Review and manage medication alerts across all patients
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
              <p className="text-dark-400 text-sm mb-1">Total Alerts</p>
              <p className="text-3xl font-bold text-white tracking-tight">{totalAlerts}</p>
            </div>
            <div className="w-12 h-12 bg-amber-500/10 rounded-xl border border-amber-500/20 flex items-center justify-center">
              <AlertTriangle className="w-6 h-6 text-amber-400" />
            </div>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-dark-400 text-sm mb-1">Patients with Alerts</p>
              <p className="text-3xl font-bold text-white tracking-tight">{kpis.patients_with_alerts ?? highRiskPatients.length}</p>
            </div>
            <div className="w-12 h-12 bg-red-500/10 rounded-xl border border-red-500/20 flex items-center justify-center">
              <Users className="w-6 h-6 text-red-400" />
            </div>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-dark-400 text-sm mb-1">Overrides Today</p>
              <p className="text-3xl font-bold text-white tracking-tight">{kpis.overrides_today ?? 0}</p>
            </div>
            <div className="w-12 h-12 bg-primary-500/10 rounded-xl border border-primary-500/20 flex items-center justify-center">
              <Shield className="w-6 h-6 text-primary-400" />
            </div>
          </div>
        </div>
      </div>

      {/* Alert Review Table */}
      <div className="card">
        <div className="p-5 sm:p-6 border-b border-dark-700">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h2 className="text-xl font-semibold text-white flex items-center space-x-2">
                <AlertTriangle className="w-5 h-5 text-amber-400" />
                <span>Alert Review</span>
              </h2>
              <p className="text-sm text-dark-400 mt-1">
                Patients requiring pharmacist review
              </p>
            </div>

            {/* Risk Filter */}
            <div className="flex items-center space-x-2">
              <Filter className="w-4 h-4 text-dark-400" />
              <select
                value={riskFilter}
                onChange={(e) => setRiskFilter(e.target.value)}
                className="input-field text-sm min-w-[180px]"
              >
                <option value="all">All Risk Levels</option>
                <option value="high">High Risk Only</option>
                <option value="medium">Medium Risk Only</option>
                <option value="low">Low Risk Only</option>
              </select>
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          {loading ? (
            <div className="p-12">
              <LoadingSpinner size="lg" message="Loading alerts..." />
            </div>
          ) : filteredPatients.length === 0 ? (
            <div className="p-12 text-center">
              <Shield className="w-12 h-12 text-dark-600 mx-auto mb-4" />
              <p className="text-dark-400">
                {riskFilter === 'all'
                  ? 'No alerts found'
                  : `No ${riskFilter} risk alerts found`}
              </p>
            </div>
          ) : (
            <table className="w-full">
              <thead className="bg-dark-900/60">
                <tr>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Patient
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Risk Level
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Readmission Risk
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Reconciled Details
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Alert Count
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Status
                  </th>
                  <th className="text-left text-xs font-medium text-dark-400 uppercase tracking-wider px-6 py-3">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-dark-700">
                {filteredPatients.map((patient) => {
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
                        <td className="px-6 py-4">
                          <div>
                            <div className="text-sm font-medium text-white">
                              Subject ID: {patient.subject_id}
                            </div>
                            <div className="text-xs text-dark-400">
                              Admission: {patient.hadm_id}
                            </div>
                          </div>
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
                            {patient.ddi_count || 0} DDI alerts
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-500/10 text-yellow-400 border border-yellow-500/20">
                            Pending Review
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
                            Review Alerts →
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
          )}
        </div>
      </div>
    </div>
  );
}
