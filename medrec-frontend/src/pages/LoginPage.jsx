import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { toast } from 'react-toastify';
import { authAPI, extractApiErrorMessage } from '../api/api';
import { useAuth } from '../contexts/AuthContext';

const LoginPage = () => {
  const navigate = useNavigate();
  const { setAuthenticatedSession } = useAuth();
  const [role, setRole] = useState('patient');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [subjectId, setSubjectId] = useState('');
  const [hadmId, setHadmId] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    const normalizedRole = role.trim().toLowerCase();

    if (normalizedRole === 'patient') {
      if (!subjectId.trim() || !hadmId.trim()) {
        setError('Subject ID and HADM ID are required for patient login');
        return;
      }
    } else if (!username.trim() || !password) {
      setError('Username and password are required');
      return;
    }

    setLoading(true);
    try {
      const payload = normalizedRole === 'patient'
        ? {
            role: 'patient',
            subject_id: Number(subjectId),
            hadm_id: Number(hadmId),
          }
        : {
            role: normalizedRole,
            username,
            password,
          };

      const response = await authAPI.login(payload);

      setAuthenticatedSession(response);

      toast.success('Login successful!');
      
      // Redirect based on role
      const dashboard = {
        admin: '/admin/dashboard',
        doctor: '/doctor/dashboard',
        pharmacist: '/pharmacist/dashboard',
        patient: '/patient/dashboard',
      }[response.role] || '/patient/dashboard';

      navigate(dashboard, { replace: true });
    } catch (err) {
      const message = extractApiErrorMessage(err, 'Login failed');
      setError(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-dark-900 px-4 py-8">
      <div className="w-full max-w-md">
        <div className="card p-6 sm:p-8">
          <h1 className="text-3xl font-bold text-white mb-2">Sign In</h1>
          <p className="text-dark-300 mb-6">Medication Reconciliation System</p>

          {error && (
            <div className="mb-6 p-3 rounded-xl bg-red-500/15 border border-red-500/40 text-red-200 text-sm">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="role" className="label">
                Role
              </label>
              <select
                id="role"
                value={role}
                onChange={(e) => setRole(e.target.value)}
                disabled={loading}
                className="input-field w-full disabled:opacity-50"
                required
              >
                <option value="patient">Patient</option>
                <option value="doctor">Doctor</option>
                <option value="pharmacist">Pharmacist</option>
                <option value="admin">Admin</option>
              </select>
            </div>

            {role === 'patient' ? (
              <>
                <div>
                  <label htmlFor="subjectId" className="label">
                    Subject ID
                  </label>
                  <input
                    id="subjectId"
                    type="number"
                    placeholder="Enter your subject ID"
                    value={subjectId}
                    onChange={(e) => setSubjectId(e.target.value)}
                    disabled={loading}
                    className="input-field w-full disabled:opacity-50"
                    required
                  />
                </div>

                <div>
                  <label htmlFor="hadmId" className="label">
                    HADM ID
                  </label>
                  <input
                    id="hadmId"
                    type="number"
                    placeholder="Enter your hospital admission ID"
                    value={hadmId}
                    onChange={(e) => setHadmId(e.target.value)}
                    disabled={loading}
                    className="input-field w-full disabled:opacity-50"
                    required
                  />
                </div>
              </>
            ) : (
              <>
            <div>
              <label htmlFor="username" className="label">
                Username
              </label>
              <input
                id="username"
                type="text"
                placeholder="Enter your username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                disabled={loading}
                autoComplete="username"
                className="input-field w-full disabled:opacity-50"
                required
              />
            </div>

            <div>
              <label htmlFor="password" className="label">
                Password
              </label>
              <input
                id="password"
                type="password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={loading}
                autoComplete="current-password"
                className="input-field w-full disabled:opacity-50"
                required
              />
            </div>
              </>
            )}

            <button
              type="submit"
              disabled={loading}
              className="btn-primary w-full"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <p className="text-center text-dark-300 text-sm mt-6">
            Need an account?{' '}
            <Link to="/signup" className="text-primary-300 hover:text-primary-200 font-semibold transition-colors">
              Create account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
