import { useCallback, useEffect, useState } from 'react';
import { dashboardAPI } from '../api/api';
import { subscribeDashboardRefresh } from '../utils/dashboardRefresh';

const AdminDashboard = () => {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadSummary = useCallback(async ({ silent = false } = {}) => {
    if (!silent) {
      setLoading(true);
    }

    try {
      const response = await dashboardAPI.getAdminSummary();
      setSummary(response.data);
      setError('');
      setLastUpdated(new Date());
    } catch (err) {
      setError(err.response?.data?.detail || 'Unable to load admin summary');
    } finally {
      if (!silent) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    const onFocus = () => loadSummary({ silent: true });
    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        loadSummary({ silent: true });
      }
    };

    const intervalId = setInterval(() => {
      loadSummary({ silent: true });
    }, 5000);

    const unsubscribeDashboardRefresh = subscribeDashboardRefresh(() => {
      loadSummary({ silent: true });
    });

    window.addEventListener('focus', onFocus);
    document.addEventListener('visibilitychange', onVisibilityChange);

    return () => {
      clearInterval(intervalId);
      unsubscribeDashboardRefresh();
      window.removeEventListener('focus', onFocus);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [loadSummary]);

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

      {loading && <div className="card p-6 text-dark-300">Loading summary...</div>}

      {error && (
        <div className="card p-6 border border-red-500/30 text-red-300">
          {error}
        </div>
      )}

      {summary && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="card p-6">
            <p className="text-dark-300 text-sm mb-2">Total Users</p>
            <p className="text-3xl font-bold tracking-tight text-white">{summary.total_users}</p>
          </div>
          <div className="card p-6">
            <p className="text-dark-300 text-sm mb-2">Active Sessions</p>
            <p className="text-3xl font-bold tracking-tight text-white">{summary.active_sessions}</p>
          </div>
          <div className="card p-6">
            <p className="text-dark-300 text-sm mb-2">Reconciliations</p>
            <p className="text-3xl font-bold tracking-tight text-white">{summary.reconciliations}</p>
          </div>
        </div>
      )}
    </div>
  );
};

export default AdminDashboard;
