import { useCallback, useEffect, useState } from 'react';
import { Activity, AlertTriangle, ShieldCheck, Users, UserCog } from 'lucide-react';
import { adminAPI } from '../../api/api';
import LoadingSpinner from '../../components/LoadingSpinner';
import StatCard from '../../components/admin/StatCard';
import { showErrorToast } from '../../utils/errorHandler';

const AdminDashboard = () => {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadSummary = useCallback(async () => {
    try {
      setLoading(true);
      const response = await adminAPI.getOverview();
      setSummary(response.data);
      setError('');
      setLastUpdated(new Date());
    } catch (err) {
      const message = err?.response?.data?.detail || 'Unable to load admin overview';
      setError(message);
      showErrorToast(err, message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);




  if (loading) {
    return (
      <div className="card p-10">
        <LoadingSpinner size="lg" message="Loading admin dashboard..." />
      </div>
    );
  }

  if (error) {
    return (
      <div className="card p-6 border border-red-500/30 text-red-300">
        {error}
      </div>
    );
  }

  if (!summary) {
    return null;
  }

  const openfdaStatus = summary.openfda_status?.status || 'down';
  const openfdaLatency = summary.openfda_status?.latency_ms;

  return (
    <div className="space-y-6">
      <div className="card p-5 sm:p-6">
        <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2">Admin Dashboard</h1>
        <p className="text-dark-300">System overview and operational metrics</p>
        {lastUpdated && (
          <p className="text-dark-400 text-xs mt-3">
            Last updated: {lastUpdated.toLocaleTimeString()}
          </p>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-4">
        <StatCard
          title="Total Users"
          value={summary.total_users}
          subtext={`${summary.doctors} doctors • ${summary.pharmacists} pharmacists`}
          icon={<Users className="w-5 h-5" />}
        />
        <StatCard
          title="Admin Accounts"
          value={summary.admins}
          subtext="System administrators"
          icon={<UserCog className="w-5 h-5" />}
        />
        <StatCard
          title="Total Alerts Generated"
          value={summary.total_alerts}
          subtext="DDI alerts only"
          icon={<AlertTriangle className="w-5 h-5" />}
        />
        <StatCard
          title="High Severity Alerts"
          value={summary.high_severity_alerts}
          subtext="High risk DDIs"
          icon={<AlertTriangle className="w-5 h-5" />}
        />
        <StatCard
          title="Overridden Alerts"
          value={summary.overridden_alerts}
          subtext="Clinician overrides"
          icon={<ShieldCheck className="w-5 h-5" />}
        />
        <StatCard
          title="System API Status (openFDA)"
          value={openfdaStatus.toUpperCase()}
          subtext={openfdaLatency ? `${openfdaLatency} ms latency` : 'No latency data'}
          icon={<Activity className="w-5 h-5" />}
        />
      </div>
    </div>
  );
};

export default AdminDashboard;
