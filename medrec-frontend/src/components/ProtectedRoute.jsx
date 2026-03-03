import { Navigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import LoadingSpinner from './LoadingSpinner';

/**
 * Protected Route Component
 * @param {Object} props
 * @param {React.ReactNode} props.children
 * @param {string[]} [props.allowedRoles] - Optional array of allowed roles
 */
const ProtectedRoute = ({ children, allowedRoles }) => {
  const { isAuthenticated, user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-dark-900">
        <LoadingSpinner size="lg" message="Loading..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  // Check role-based access if allowedRoles is specified (CHANGE 2: RBAC enforcement)
  if (allowedRoles && allowedRoles.length > 0) {
    if (!user || !user.role || !allowedRoles.includes(user.role)) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-dark-900">
          <div className="card p-8 max-w-md text-center">
            <h2 className="text-2xl font-bold text-red-400 mb-4">Access Denied</h2>
            <p className="text-dark-300 mb-6">
              You do not have permission to access this page.
            </p>
            <p className="text-sm text-dark-400 mb-6">
              <strong>Required role:</strong> {allowedRoles.join(' or ')}
              <br />
              <strong>Your role:</strong> {user?.role || 'none'}
            </p>
            <a 
              href="/" 
              className="inline-block px-4 py-2 bg-teal-500 hover:bg-teal-600 text-white text-sm font-semibold rounded transition-colors"
            >
              Go to Your Dashboard
            </a>
          </div>
        </div>
      );
    }
  }

  return children;
};

export default ProtectedRoute;
