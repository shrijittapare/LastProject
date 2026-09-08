import axios from 'axios';

const API_BASE_URL = 'http://localhost:5000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const chequeAPI = {
  uploadCheque: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post('/api/cheques/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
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

  submitReviewDecision: async (id, payload) => {
    const response = await api.post(`/api/cheques/${id}/review-decision`, payload);
    return response.data;
  },

  getDashboardStats: async () => {
    const response = await api.get('/api/cheques/stats');
    return response.data;
  },
};

export const auditAPI = {
  getAuditLogs: async () => {
    const response = await api.get('/api/audit-logs');
    return response.data;
  },

  getRecentLogs: async (hours = 24) => {
    const response = await api.get(`/api/audit-logs/recent?hours=${hours}`);
    return response.data;
  },
};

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
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  updateCustomer: async (id, formData) => {
    const response = await api.put(`/api/customers/${id}`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  deleteCustomer: async (id) => {
    const response = await api.delete(`/api/customers/${id}`);
    return response.data;
  },
};

export default api;
