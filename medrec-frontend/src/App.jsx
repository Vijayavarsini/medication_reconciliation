import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { useAuth } from './contexts/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import ErrorBoundary from './components/ErrorBoundary';
import DashboardLayout from './layouts/DashboardLayout';

// Pages
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import DoctorDashboard from './pages/DoctorDashboard';
import PharmacistDashboard from './pages/PharmacistDashboard';
import PatientDashboard from './pages/PatientDashboard';
import AdminDashboard from './pages/admin/AdminDashboard';
import UserManagement from './pages/admin/UserManagement';
import PatientSearchPage from './pages/PatientSearchPage';
import TimelineSearchPage from './pages/TimelineSearchPage';
import PatientDetail from './pages/PatientDetail';
import PatientTimeline from './pages/PatientTimeline';

// CHANGE 1: Proper root redirect - defaults to login, only authenticated users go to dashboard
function RootRedirect() {
  const { isAuthenticated, user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-blue-900">
        <div className="text-center">
          <div className="inline-block animate-spin rounded-full h-12 w-12 border-b-2 border-yellow-300 mb-4"></div>
          <p className="text-yellow-200 text-2xl font-bold">Loading auth...</p>
        </div>
      </div>
    );
  }

  // Not authenticated - redirect to login (CHANGE 1: default route is login)
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  // Authenticated but no valid role - redirect to login (stale/invalid session)
  if (!user || !user.role) {
    return <Navigate to="/login" replace />;
  }

  // Authenticated with valid role - redirect to appropriate dashboard (CHANGE 1: role-based redirect)
  const dashboard = {
    admin: '/admin/dashboard',
    doctor: '/doctor/dashboard',
    pharmacist: '/pharmacist/dashboard',
    patient: '/patient/dashboard',
  }[user.role] || '/login';

  return <Navigate to={dashboard} replace />;
}

function App() {
  return (
    <Router>
      <AuthProvider>
        <ErrorBoundary>
          <Routes>
          {/* Public Routes - Login and Signup */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />

          {/* CHANGE 1: Root defaults to login, not dashboard */}
          <Route path="/" element={<RootRedirect />} />

          {/* Protected Routes with Dashboard Layout */}
          
          {/* Admin Routes */}
          <Route
            path="/admin/dashboard"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <DashboardLayout hideTopIcons>
                  <AdminDashboard />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          <Route
            path="/admin/users"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <DashboardLayout hideTopIcons>
                  <UserManagement />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Doctor Routes */}
          <Route
            path="/doctor/dashboard"
            element={
              <ProtectedRoute allowedRoles={['doctor']}>
                <DashboardLayout>
                  <DoctorDashboard />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Pharmacist Routes */}
          <Route
            path="/pharmacist/dashboard"
            element={
              <ProtectedRoute allowedRoles={['pharmacist']}>
                <DashboardLayout>
                  <PharmacistDashboard />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Patient Routes */}
          <Route
            path="/patient/dashboard"
            element={
              <ProtectedRoute allowedRoles={['patient']}>
                <DashboardLayout>
                  <PatientDashboard />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          <Route
            path="/patients"
            element={
              <ProtectedRoute allowedRoles={['doctor', 'pharmacist']}>
                <DashboardLayout>
                  <PatientSearchPage />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          <Route
            path="/timeline"
            element={
              <ProtectedRoute allowedRoles={['doctor']}>
                <DashboardLayout>
                  <TimelineSearchPage />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Shared Protected Routes */}
          <Route
            path="/patient/:subjectId/:hadmId"
            element={
              <ProtectedRoute allowedRoles={['doctor', 'pharmacist']}>
                <DashboardLayout>
                  <PatientDetail />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          <Route
            path="/timeline/:subjectId"
            element={
              <ProtectedRoute allowedRoles={['doctor']}>
                <DashboardLayout>
                  <PatientTimeline />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* 404 Fallback */}
          <Route
            path="*"
            element={
              <div className="min-h-screen flex items-center justify-center bg-dark-900">
                <div className="card p-8 max-w-md text-center">
                  <h1 className="text-4xl font-bold text-white mb-4">404</h1>
                  <p className="text-dark-300 mb-6">Page not found</p>
                  <a href="/" className="btn-primary inline-block">
                    Go to Dashboard
                  </a>
                </div>
              </div>
            }
          />
          </Routes>
        </ErrorBoundary>
      </AuthProvider>
    </Router>
  );
}

export default App;
