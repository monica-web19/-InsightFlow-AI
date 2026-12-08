import api from './api';

export const workspaceService = {
  async getWorkspaces() {
    const { data } = await api.get('/api/workspaces');
    return data;
  },

  async createWorkspace(payload) {
    const { data } = await api.post('/api/workspaces', payload);
    return data;
  },

  async updateWorkspace(workspaceId, payload) {
    const { data } = await api.patch(`/api/workspaces/${workspaceId}`, payload);
    return data;
  },

  async deleteWorkspace(workspaceId) {
    const { data } = await api.delete(`/api/workspaces/${workspaceId}`);
    return data;
  },

  async getProjects({ workspaceId = null, sortBy = 'recent', search = '' } = {}) {
    const params = { sort_by: sortBy };
    if (workspaceId) params.workspace_id = workspaceId;
    if (search) params.search = search;
    const { data } = await api.get('/api/projects', { params });
    return data;
  },

  async createProject(payload) {
    const { data } = await api.post('/api/projects', payload);
    return data;
  },

  async getProjectDetail(projectId) {
    const { data } = await api.get(`/api/projects/${projectId}`);
    return data;
  },

  async updateProject(projectId, payload) {
    const { data } = await api.patch(`/api/projects/${projectId}`, payload);
    return data;
  },

  async deleteProject(projectId) {
    const { data } = await api.delete(`/api/projects/${projectId}`);
    return data;
  },
};
