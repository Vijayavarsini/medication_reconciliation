import { createContext, useContext, useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'react-toastify';
import { authAPI, getStoredAuth, setStoredAuth, clearStoredAuth } from '../api/api';

/**
 * @typedef {Object} User
 * @property {string} username
 * @property {string} role - 'doctor' | 'pharmacist' | 'patient'
 */

/**
 * @typedef {Object} AuthContextType
 * @property {User | null} user
 * @property {string | null} accessToken
 * @property {boolean} isAuthenticated
 * @property {boolean} loading
 * @property {(session: { access_token: string, refresh_token?: string, username?: string, role?: string, subject_id?: number, hadm_id?: number }) => void} setAuthenticatedSession
 * @property {() => void} logout
 */

const AuthContext = createContext(/** @type {AuthContextType | undefined} */ (undefined));

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    try {
      const { accessToken: storedAccessToken, user: storedUser } = getStoredAuth();
      if (storedAccessToken && storedUser) {
        setAccessToken(storedAccessToken);
        setUser(storedUser);
      }
    } catch (error) {
      console.error('Failed to initialize auth state:', error);
      clearStoredAuth();
    }

    setLoading(false);
  }, []);

  const setAuthenticatedSession = (session) => {
    const userPayload = {
      username: session.username,
      role: session.role,
      subject_id: session.subject_id,
      hadm_id: session.hadm_id,
    };

    setStoredAuth({
      accessToken: session.access_token,
      refreshToken: session.refresh_token,
      user: userPayload,
    });

    setAccessToken(session.access_token);
    setUser(userPayload);
  };

  const logout = async () => {
    try {
      if (accessToken) {
        await authAPI.logout();
      }
    } catch {
      // best-effort logout
    } finally {
      clearStoredAuth();
      setAccessToken(null);
      setUser(null);
      toast.info('Logged out successfully');
      navigate('/login');
    }
  };

  const value = {
    user,
    accessToken,
    isAuthenticated: !!accessToken,
    loading,
    setAuthenticatedSession,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

/**
 * Custom hook to use auth context
 * @returns {AuthContextType}
 */
export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export default AuthContext;
