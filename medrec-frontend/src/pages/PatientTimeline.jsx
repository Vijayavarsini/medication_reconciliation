import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Clock, TrendingUp, AlertTriangle } from 'lucide-react';
import { timelineAPI } from '../api/api';
import { showErrorToast } from '../utils/errorHandler';
import LoadingSpinner from '../components/LoadingSpinner';
import RiskBadge from '../components/RiskBadge';

export default function PatientTimeline() {
  const { subjectId } = useParams();
  const navigate = useNavigate();
  const [timeline, setTimeline] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (subjectId) {
      fetchTimeline();
    }
  }, [subjectId]);

  const dedupeTimelineByAdmission = (entries) => {
    const latestByHadm = new Map();

    const getEpoch = (value) => {
      if (!value) return Number.NEGATIVE_INFINITY;
      const parsed = Date.parse(value);
      return Number.isNaN(parsed) ? Number.NEGATIVE_INFINITY : parsed;
    };

    (entries || []).forEach((entry, index) => {
      const hadmKey =
        entry?.hadm_id !== undefined && entry?.hadm_id !== null
          ? String(entry.hadm_id).trim()
          : `idx:${index}`;

      const incomingEpoch = getEpoch(entry?.timestamp || entry?.admission_date);
      const existing = latestByHadm.get(hadmKey);

      if (!existing || incomingEpoch > existing.epoch) {
        latestByHadm.set(hadmKey, { entry, epoch: incomingEpoch });
      }
    });

    return Array.from(latestByHadm.values())
      .map((item) => item.entry)
      .sort(
        (a, b) =>
          getEpoch(a?.timestamp || a?.admission_date) -
          getEpoch(b?.timestamp || b?.admission_date)
      );
  };

  const fetchTimeline = async () => {
    setLoading(true);
    try {
      const response = await timelineAPI.getTimeline(subjectId);
      setTimeline(dedupeTimelineByAdmission(response.data || []));
    } catch (error) {
      console.error('Failed to fetch timeline:', error);
      showErrorToast(error, 'Failed to load patient timeline');
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateString) => {
    if (!dateString) return 'N/A';
    try {
      return new Date(dateString).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
      });
    } catch {
      return dateString;
    }
  };

  const handleViewDetail = (hadmId) => {
    navigate(`/patient/${subjectId}/${hadmId}`);
  };

  if (loading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <LoadingSpinner size="lg" message="Loading timeline..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Back Button */}
      <button
        onClick={() => navigate(-1)}
        className="flex items-center space-x-2 text-dark-300 hover:text-white transition-colors"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back to Dashboard</span>
      </button>

      {/* Header */}
      <div className="card p-6">
        <div className="flex items-center space-x-4">
          <div className="w-12 h-12 bg-primary-500/10 rounded-full flex items-center justify-center">
            <Clock className="w-6 h-6 text-primary-400" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white">Patient Timeline</h1>
            <p className="text-dark-300 text-sm mt-1">
              Subject ID: <span className="text-white font-medium">{subjectId}</span>
            </p>
          </div>
        </div>
      </div>

      {/* Timeline */}
      {timeline.length === 0 ? (
        <div className="card p-12 text-center">
          <Clock className="w-12 h-12 text-dark-600 mx-auto mb-4" />
          <p className="text-dark-400">No timeline data available for this patient</p>
        </div>
      ) : (
        <div className="relative">
          {/* Timeline Line */}
          <div className="absolute left-8 top-0 bottom-0 w-0.5 bg-dark-700" />

          {/* Timeline Items */}
          <div className="space-y-6">
            {timeline.map((item, index) => {
              const riskLevel =
                item.risk_score >= 7 ? 'High' : item.risk_score >= 4 ? 'Medium' : 'Low';

              return (
                <div key={index} className="relative pl-20">
                  {/* Timeline Dot */}
                  <div
                    className={`absolute left-6 w-5 h-5 rounded-full border-4 border-dark-900 ${
                      riskLevel === 'High'
                        ? 'bg-red-500'
                        : riskLevel === 'Medium'
                        ? 'bg-amber-500'
                        : 'bg-green-500'
                    }`}
                  />

                  {/* Timeline Card */}
                  <div className="card p-6 hover:shadow-card-hover transition-shadow">
                    <div className="flex items-start justify-between mb-4">
                      <div>
                        <h3 className="text-lg font-semibold text-white mb-1">
                          Admission {item.hadm_id}
                        </h3>
                        <p className="text-sm text-dark-400">
                          {formatDate(item.timestamp || item.admission_date)}
                        </p>
                      </div>
                      <RiskBadge level={riskLevel} score={item.risk_score} />
                    </div>

                    <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mb-4">
                      <div className="flex items-center space-x-2">
                        <div className="w-8 h-8 bg-primary-500/10 rounded flex items-center justify-center">
                          <TrendingUp className="w-4 h-4 text-primary-400" />
                        </div>
                        <div>
                          <p className="text-xs text-dark-400">Risk Score</p>
                          <p className="text-sm font-semibold text-white">
                            {item.risk_score || 0}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center space-x-2">
                        <div className="w-8 h-8 bg-blue-500/10 rounded flex items-center justify-center">
                          <span className="text-sm font-bold text-blue-400">Rx</span>
                        </div>
                        <div>
                          <p className="text-xs text-dark-400">Medications</p>
                          <p className="text-sm font-semibold text-white">
                            {item.medication_count || 0}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center space-x-2">
                        <div className="w-8 h-8 bg-amber-500/10 rounded flex items-center justify-center">
                          <AlertTriangle className="w-4 h-4 text-amber-400" />
                        </div>
                        <div>
                          <p className="text-xs text-dark-400">DDI Alerts</p>
                          <p className="text-sm font-semibold text-white">
                            {item.ddi_count || 0}
                          </p>
                        </div>
                      </div>
                    </div>

                    <button
                      onClick={() => handleViewDetail(item.hadm_id)}
                      className="btn-secondary w-full text-sm"
                    >
                      View Full Reconciliation
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Summary Stats */}
      {timeline.length > 0 && (
        <div className="card p-6">
          <h2 className="text-lg font-semibold text-white mb-4">Summary Statistics</h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="p-4 bg-dark-900/50 rounded-lg border border-dark-700">
              <p className="text-xs text-dark-400 mb-1">Total Admissions</p>
              <p className="text-2xl font-bold text-white">{timeline.length}</p>
            </div>
            <div className="p-4 bg-dark-900/50 rounded-lg border border-dark-700">
              <p className="text-xs text-dark-400 mb-1">Average Risk Score</p>
              <p className="text-2xl font-bold text-white">
                {(
                  timeline.reduce((sum, item) => sum + (item.risk_score || 0), 0) /
                  timeline.length
                ).toFixed(1)}
              </p>
            </div>
            <div className="p-4 bg-dark-900/50 rounded-lg border border-dark-700">
              <p className="text-xs text-dark-400 mb-1">Total Medications</p>
              <p className="text-2xl font-bold text-white">
                {timeline.reduce((sum, item) => sum + (item.medication_count || 0), 0)}
              </p>
            </div>
            <div className="p-4 bg-dark-900/50 rounded-lg border border-dark-700">
              <p className="text-xs text-dark-400 mb-1">Total DDI Alerts</p>
              <p className="text-2xl font-bold text-white">
                {timeline.reduce((sum, item) => sum + (item.ddi_count || 0), 0)}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
