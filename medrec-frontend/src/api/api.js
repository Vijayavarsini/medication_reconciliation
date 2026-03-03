import axios from "axios";
import { toast } from "react-toastify";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const ACCESS_TOKEN_KEY = "access_token";
const REFRESH_TOKEN_KEY = "refresh_token";
const USER_KEY = "user";

const stringifyErrorDetail = (detail) => {
  if (typeof detail === 'string') {
    return detail;
  }

  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => {
        if (typeof item === 'string') {
          return item;
        }

        if (item && typeof item === 'object') {
          const location = Array.isArray(item.loc) ? item.loc.join('.') : 'field';
          const message = item.msg || item.message || JSON.stringify(item);
          return `${location}: ${message}`;
        }

        return String(item);
      })
      .filter(Boolean);

    return parts.join('; ');
  }

  if (detail && typeof detail === 'object') {
    return detail.message || JSON.stringify(detail);
  }

  return '';
};

export const extractApiErrorMessage = (error, fallback = 'An error occurred') => {
  if (!error) {
    return fallback;
  }

  const detail = error.response?.data?.detail;
  const message = error.response?.data?.message;

  const normalizedDetail = stringifyErrorDetail(detail);
  if (normalizedDetail) {
    return normalizedDetail;
  }

  if (typeof message === 'string' && message.trim()) {
    return message;
  }

  if (typeof error.message === 'string' && error.message.trim()) {
    return error.message;
  }

  return fallback;
};

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

const refreshClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const getStoredAuth = () => {
  const accessToken = localStorage.getItem(ACCESS_TOKEN_KEY);
  const refreshToken = localStorage.getItem(REFRESH_TOKEN_KEY);
  const rawUser = localStorage.getItem(USER_KEY);

  return {
    accessToken,
    refreshToken,
    user: rawUser ? JSON.parse(rawUser) : null,
  };
};

export const setStoredAuth = ({ accessToken, refreshToken, user }) => {
  if (accessToken) {
    localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
  }

  if (refreshToken) {
    localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
  }

  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
};

export const clearStoredAuth = () => {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
};

let refreshPromise = null;

const refreshAccessToken = async () => {
  const { refreshToken } = getStoredAuth();

  if (!refreshToken) {
    throw new Error('No refresh token available');
  }

  const response = await refreshClient.post('/auth/refresh', {
    refresh_token: refreshToken,
  });

  const { access_token, refresh_token, username, role, subject_id, hadm_id } = response.data;
  setStoredAuth({
    accessToken: access_token,
    refreshToken: refresh_token,
    user: { username, role, subject_id, hadm_id },
  });

  return access_token;
};

// Request interceptor - Add Bearer token
api.interceptors.request.use(
  (config) => {
    const { accessToken: token } = getStoredAuth();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor - Handle errors globally
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response) {
      const originalRequest = error.config;

      if (
        error.response.status === 401 &&
        originalRequest &&
        !originalRequest._retry &&
        !originalRequest.url?.includes('/auth/login') &&
        !originalRequest.url?.includes('/auth/signup') &&
        !originalRequest.url?.includes('/auth/register') &&
        !originalRequest.url?.includes('/auth/refresh')
      ) {
        originalRequest._retry = true;

        try {
          if (!refreshPromise) {
            refreshPromise = refreshAccessToken().finally(() => {
              refreshPromise = null;
            });
          }

          const newAccessToken = await refreshPromise;
          originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
          return api(originalRequest);
        } catch {
          clearStoredAuth();
          window.location.href = '/login';
          toast.error('Session expired. Please login again.');
          return Promise.reject(error);
        }
      }

      // Handle other errors
      const message = extractApiErrorMessage(error);
      console.error('API Error:', message);
    } else if (error.request) {
      console.error('Network Error:', error.request);
      toast.error('Network error. Please check your connection.');
    } else {
      console.error('Error:', error.message);
    }
    
    return Promise.reject(error);
  }
);

// API Helper Functions

/**
 * Reconciliation endpoints
 */
export const reconciliationAPI = {
  /**
   * Get reconciliation for a patient
   * @param {number} subjectId
   * @param {number} hadmId
   */
  getReconciliation: (subjectId, hadmId) => 
    api.get(`/reconciliation/${subjectId}/${hadmId}`),
};

/**
 * Dashboard endpoints
 */
export const dashboardAPI = {
  /**
   * Get high-risk patients
   */
  getHighRiskPatients: (options = {}) => {
    const params = options.refresh ? { _ts: Date.now() } : undefined;
    return api.get('/dashboard/high-risk', { params });
  },

  /**
   * Get pharmacist KPI metrics (real aggregated values)
   */
  getPharmacistKpis: () =>
    api.get('/dashboard/pharmacist-kpis'),

  /**
   * Get admin summary (admin only)
   */
  getAdminSummary: () =>
    api.get('/dashboard/admin-summary'),

  /**
   * Get authenticated patient dashboard summary
   */
  getPatientDashboard: () =>
    api.get('/dashboard/patient-me'),
  
  /**
   * Get audit logs (admin only)
   */
  getAuditLogs: () => 
    api.get('/admin/audit-logs'),
};

/**
 * Admin endpoints
 */
export const adminAPI = {
  /**
   * Get admin overview metrics
   */
  getOverview: () => api.get('/admin/overview'),

  /**
   * List users with pagination and filters
   */
  listUsers: (params) => api.get('/admin/users', { params }),

  /**
   * Create a new clinician/admin user
   */
  createUser: (payload) => api.post('/admin/users', payload),

  /**
   * Update user role
   */
  updateUser: (username, payload) => api.patch(`/admin/users/${username}`, payload),

  /**
   * Update user status
   */
  updateUserStatus: (username, payload) => api.patch(`/admin/users/${username}/status`, payload),
};

/**
 * Alert endpoints
 */
export const alertsAPI = {
  /**
   * Override an alert
   * @param {Object} overrideData
   * @param {number} overrideData.subject_id
   * @param {number} overrideData.hadm_id
   * @param {string} overrideData.drug_a
   * @param {string} overrideData.drug_b
   * @param {string} overrideData.override_reason
   * @param {string} overrideData.action_taken
   */
  overrideAlert: (overrideData) => 
    api.post('/alerts/override', overrideData),

  /**
   * Override an escalated DDI (v2 workflow)
   * @param {Object} overrideData
   * @param {string} overrideData.notification_id
   * @param {string} overrideData.override_reason
   * @param {string} overrideData.action_taken
   * @param {string} [overrideData.clinical_justification]
   */
  overrideAlertV2: (overrideData) =>
    api.post('/alerts/override/v2', overrideData),
};

/**
 * DDI Alerts endpoints (v2 workflow)
 */
export const ddiAlertsAPI = {
  /**
   * Get all detected DDI alerts for an admission (Pharmacist only)
   * @param {number} subjectId
   * @param {number} hadmId
   */
  getPharmacistAlerts: (subjectId, hadmId) =>
    api.get(`/ddi-alerts/${subjectId}/${hadmId}`),

  /**
   * Get only escalated DDI alerts for an admission (Doctor only)
   * @param {number} subjectId
   * @param {number} hadmId
   */
  getDoctorAlerts: (subjectId, hadmId) =>
    api.get(`/ddi-alerts/escalated/${subjectId}/${hadmId}`),

  /**
   * Get list of available doctors (Pharmacist only)
   */
  getDoctors: () =>
    api.get('/auth/doctors'),

  /**
   * Escalate a DDI alert to specific doctor (Pharmacist only)
   * @param {string} alertId
   * @param {string} doctorId
   * @param {string} escalationReason
   */
  escalate: (alertId, doctorId, escalationReason) =>
    api.post(`/ddi-alerts/${alertId}/escalate`, {
      doctor_id: doctorId,
      escalation_reason: escalationReason,
    }),

  /**
   * Accept an escalated DDI notification (Doctor only)
   * @param {string} notificationId
   * @param {string|null} doctorNote
   */
  acceptEscalated: (notificationId, doctorNote = null) =>
    api.post(`/ddi-alerts/notifications/${notificationId}/accept`, {
      doctor_note: doctorNote,
    }),

  /**
   * Get all pending DDI alerts for pharmacist review
   */
  getPendingReview: () =>
    api.get('/ddi-alerts/pending-review'),

  /**
   * Get all escalations for current doctor
   */
  getMyEscalations: () =>
    api.get('/ddi-alerts/my-escalations'),
};

/**
 * Timeline endpoints
 */
export const timelineAPI = {
  /**
   * Get patient timeline
   * @param {number} subjectId
   */
  getTimeline: (subjectId) => 
    api.get(`/timeline/${subjectId}`),
};

/**
 * Patient endpoints
 */
export const patientsAPI = {
  /**
   * Get all patients
   */
  getPatients: () => 
    api.get('/patients/'),
};

/**
 * Auth endpoints
 */
export const authAPI = {
  /**
   * Register a new user
   * @param {Object} userData
   * @param {string} userData.username
   * @param {string} userData.password
   * @param {string} userData.role
   */
  signup: async (userData) => {
    const response = await api.post('/auth/signup', userData);
    return response.data;
  },

  register: async (userData) => {
    const response = await api.post('/auth/register', userData);
    return response.data;
  },
  
  /**
   * Login
   * @param {Object} payload
   */
  login: async (payload) => {
    const response = await api.post('/auth/login', payload);
    return response.data;
  },

  refresh: (refreshToken) =>
    api.post('/auth/refresh', { refresh_token: refreshToken }),

  logout: () =>
    api.post('/auth/logout'),

  me: () =>
    api.get('/auth/me'),
};

export default api;
