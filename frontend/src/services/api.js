import axios from 'axios';

const API_BASE_URL = 'http://localhost:5000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ─── JWT helpers ────────────────────────────────────────────────────────────
export function setAuthToken(token) {
  if (token) {
    api.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  }
}

export function clearAuthToken() {
  delete api.defaults.headers.common['Authorization'];
}

// ─── Response interceptor: surface auth errors clearly ───────────────────────
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 || err.response?.status === 403) {
      // Let calling code or AuthContext handle it; just re-throw
      return Promise.reject(err);
    }
    return Promise.reject(err);
  }
);

// ─── Auth API ────────────────────────────────────────────────────────────────
export const authAPI = {
  /**
   * Full credential login → returns TokenResponse from /api/auth/token
   */
  login: async (username, password) => {
    const response = await api.post('/api/auth/token', { username, password });
    return response.data;
  },

  /**
   * One-click demo token for a given role (no password needed)
   */
  getDemoToken: async (role) => {
    const response = await api.post(`/api/auth/demo-token?role=${role}`);
    return response.data;
  },

  /**
   * Return the profile bound to the current Bearer token
   */
  getMe: async () => {
    const response = await api.get('/api/auth/me');
    return response.data;
  },

  /**
   * List all demo user credentials (username / role / name)
   */
  getDemoUsers: async () => {
    const response = await api.get('/api/auth/demo-users');
    return response.data;
  },
};

// ─── Cheques API ─────────────────────────────────────────────────────────────
export const chequeAPI = {
  uploadCheque: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post('/api/cheques/upload?auto_analyze=false', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },

  getCheques: async () => {
    const response = await api.get('/api/cheques');
    return response.data;
  },

  getChequeDetails: async (id) => {
    const response = await api.get(`/api/cheques/${id}`);
    return response.data;
  },

  analyzeCheque: async (id) => {
    const response = await api.post(`/api/cheques/${id}/analyze`);
    return response.data;
  },

  /**
   * Submit a manual review decision. Reviewer identity is extracted
   * server-side from the JWT — the body no longer needs reviewer_id.
   */
  submitReviewDecision: async (id, payload) => {
    const response = await api.post(`/api/cheques/${id}/review-decision`, payload);
    return response.data;
  },

  getDashboardStats: async () => {
    const response = await api.get('/api/cheques/stats');
    return response.data;
  },

  /** XGBoost / SHAP fraud risk explanation for a cheque */
  getFraudExplanation: async (id) => {
    const response = await api.get(`/api/cheques/${id}/fraud-explanation`);
    return response.data;
  },
};

// ─── Audit API ───────────────────────────────────────────────────────────────
export const auditAPI = {
  getAuditLogs: async () => {
    const response = await api.get('/api/audit-logs');
    return response.data;
  },

  getRecentLogs: async (hours = 24) => {
    const response = await api.get(`/api/audit-logs/recent?hours=${hours}`);
    return response.data;
  },

  /**
   * Verify the integrity of the cryptographic SHA-256 hash chain
   */
  verifyChain: async () => {
    const response = await api.get('/api/audit-logs/verify-chain');
    return response.data;
  },

  /**
   * Model Drift Monitoring: Precision, Recall, F1, Override Rate & Alerts
   */
  getDriftMetrics: async (days = 7) => {
    const response = await api.get(`/api/audit-logs/drift-metrics?days=${days}`);
    return response.data;
  },

  /**
   * Auditor-model feedback logs
   */
  getDriftFeedback: async (days = 30, limit = 100) => {
    const response = await api.get(`/api/audit-logs/drift-feedback?days=${days}&limit=${limit}`);
    return response.data;
  },
};

// ─── Customer API ─────────────────────────────────────────────────────────────
export const customerAPI = {
  getCustomers: async (search = '') => {
    const params = search ? { search } : {};
    const response = await api.get('/api/customers', { params });
    return response.data;
  },

  getCustomer: async (id) => {
    const response = await api.get(`/api/customers/${id}`);
    return response.data;
  },

  getCustomerByAccount: async (accountNumber) => {
    const response = await api.get(`/api/customers/account/${accountNumber}`);
    return response.data;
  },

  createCustomer: async (formData) => {
    const response = await api.post('/api/customers', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },

  updateCustomer: async (id, formData) => {
    const response = await api.put(`/api/customers/${id}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },

  deleteCustomer: async (id) => {
    const response = await api.delete(`/api/customers/${id}`);
    return response.data;
  },
};

export default api;
