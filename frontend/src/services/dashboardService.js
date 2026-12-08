import api from './api';

export const dashboardService = {
  async getOverview() {
    const { data } = await api.get('/api/dashboard/overview');
    return data;
  },

  async getWorkspaces() {
    const { data } = await api.get('/api/dashboard/workspaces');
    return data;
  },

  async createWorkspace(payload) {
    const { data } = await api.post('/api/dashboard/workspaces', payload);
    return data;
  },

  async getDatasets() {
    const { data } = await api.get('/api/dashboard/datasets');
    return data;
  },

  async getHistory() {
    const { data } = await api.get('/api/dashboard/history');
    return data;
  },
};
