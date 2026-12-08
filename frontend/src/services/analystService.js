import api from './api';

function triggerBlobDownload(blobData, mimeType, filename) {
  const blob = blobData instanceof Blob ? blobData : new Blob([blobData], { type: mimeType });
  const typedBlob = mimeType && blob.type !== mimeType ? new Blob([blob], { type: mimeType }) : blob;
  const url = window.URL.createObjectURL(typedBlob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export const analystService = {
  async getStatus() {
    const { data } = await api.get('/api/analyst/status');
    return data;
  },

  async listSessions(projectId, search = '') {
    const params = {};
    if (projectId) params.project_id = projectId;
    if (search && search.trim()) params.search = search.trim();
    const { data } = await api.get('/api/analyst/sessions', { params });
    return data;
  },

  async renameSession(sessionId, title) {
    const { data } = await api.patch(`/api/analyst/sessions/${sessionId}`, { title });
    return data;
  },

  async createSession(payload) {
    const { data } = await api.post('/api/analyst/sessions', payload);
    return data;
  },

  async getSessionDetail(sessionId) {
    const { data } = await api.get(`/api/analyst/sessions/${sessionId}`);
    return data;
  },

  async deleteSession(sessionId) {
    const { data } = await api.delete(`/api/analyst/sessions/${sessionId}`);
    return data;
  },

  async sendMessage(payload) {
    const { data } = await api.post('/api/analyst/chat', payload, {
      timeout: 90000,
    });
    return data;
  },

  async getExecutionLogs(projectId) {
    const { data } = await api.get('/api/analyst/logs', {
      params: projectId ? { project_id: projectId } : {},
    });
    return data;
  },

  // Document Knowledge Base (RAG)
  async listDocuments(projectId) {
    const { data } = await api.get('/api/documents', {
      params: projectId ? { project_id: projectId } : {},
    });
    return data;
  },

  async uploadDocument({ projectId, file }) {
    const formData = new FormData();
    formData.append('project_id', String(projectId));
    formData.append('file', file);
    const { data } = await api.post('/api/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
    });
    return data;
  },

  async searchDocuments(payload) {
    const { data } = await api.post('/api/documents/search', payload);
    return data;
  },

  async askDocuments(payload) {
    const { data } = await api.post('/api/documents/ask', payload, { timeout: 90000 });
    return data;
  },

  async deleteDocument(docId) {
    const { data } = await api.delete(`/api/documents/${docId}`);
    return data;
  },

  // Visualizations
  async getAutoDashboard(projectId, datasetId) {
    const { data } = await api.get('/api/visualizations/auto-dashboard', {
      params: { project_id: projectId, dataset_id: datasetId },
      timeout: 45000,
    });
    return data;
  },

  async getVisualizationRecommendations(projectId, datasetId) {
    const { data } = await api.get('/api/visualizations/recommendations', {
      params: { project_id: projectId, dataset_id: datasetId },
    });
    return data;
  },

  async listVisualizations(projectId) {
    const { data } = await api.get('/api/visualizations', {
      params: projectId ? { project_id: projectId } : {},
    });
    return data;
  },

  async generateVisualization(payload) {
    const { data } = await api.post('/api/visualizations/generate', payload);
    return data;
  },

  async deleteVisualization(vizId) {
    const { data } = await api.delete(`/api/visualizations/${vizId}`);
    return data;
  },

  async exportDashboardPdf({ projectId, datasetId, datasetName = 'dashboard', chartImages = {} }) {
    const response = await api.post(
      '/api/visualizations/export-pdf',
      {
        project_id: projectId,
        dataset_id: datasetId,
        title: `${datasetName} — Analytics Dashboard`,
        chart_images: chartImages,
      },
      { responseType: 'blob', timeout: 60000 },
    );
    const safeName = String(datasetName || 'dashboard').replace(/[^a-z0-9_-]/gi, '_');
    triggerBlobDownload(response.data, 'application/pdf', `${safeName}_dashboard.pdf`);
  },

  async exportDashboardExcel({ projectId, datasetId, datasetName = 'dashboard' }) {
    const response = await api.get('/api/visualizations/export-excel', {
      params: { project_id: projectId, dataset_id: datasetId },
      responseType: 'blob',
      timeout: 60000,
    });
    const safeName = String(datasetName || 'dashboard').replace(/[^a-z0-9_-]/gi, '_');
    triggerBlobDownload(
      response.data,
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      `${safeName}_workbook.xlsx`,
    );
  },

  // ML Predictions
  async getMLAlgorithms() {
    const { data } = await api.get('/api/predictions/algorithms');
    return data;
  },

  async listPredictions(projectId) {
    const { data } = await api.get('/api/predictions', {
      params: projectId ? { project_id: projectId } : {},
    });
    return data;
  },

  async runPrediction(payload) {
    const { data } = await api.post('/api/predictions/run', payload, { timeout: 90000 });
    return data;
  },

  async compareModels(payload) {
    const { data } = await api.post('/api/predictions/compare', payload, { timeout: 120000 });
    return data;
  },

  async exportPredictionCsv(predId, taskType = 'model') {
    const response = await api.get(`/api/predictions/${predId}/export`, { responseType: 'blob' });
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `predictions_${predId}_${taskType}.csv`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },

  async deletePrediction(predId) {
    const { data } = await api.delete(`/api/predictions/${predId}`);
    return data;
  },

  // Reports
  async listReports(projectId) {
    const { data } = await api.get('/api/reports', {
      params: projectId ? { project_id: projectId } : {},
    });
    return data;
  },

  async generateReport(payload) {
    const { data } = await api.post('/api/reports/generate', payload);
    return data;
  },

  async downloadReport(reportId, title, format) {
    const response = await api.get(`/api/reports/${reportId}/download`, {
      responseType: 'blob',
      timeout: 60000,
    });
    const extMap = { PDF: '.pdf', XLSX: '.xlsx', JSON: '.json', HTML: '.html', Markdown: '.md' };
    const mimeMap = {
      PDF: 'application/pdf',
      XLSX: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      JSON: 'application/json',
      HTML: 'text/html',
      Markdown: 'text/markdown',
    };
    const ext = extMap[format] || '.md';
    const mime = mimeMap[format] || 'application/octet-stream';
    const safeTitle = String(title || 'report').replace(/[^a-z0-9_-]/gi, '_');
    triggerBlobDownload(response.data, mime, `${safeTitle}${ext}`);
  },

  async deleteReport(reportId) {
    const { data } = await api.delete(`/api/reports/${reportId}`);
    return data;
  },
};

export const settingsService = {
  async getPreferences() {
    const { data } = await api.get('/api/settings/preferences');
    return data;
  },
  async updatePreferences(payload) {
    const { data } = await api.put('/api/settings/preferences', payload);
    return data;
  },
  async changePassword(payload) {
    const { data } = await api.post('/api/settings/password', payload);
    return data;
  },
  async revokeAllSessions() {
    const { data } = await api.post('/api/settings/sessions/revoke-all');
    return data;
  },
  async deleteAccount(confirmation) {
    const { data } = await api.delete('/api/settings/account', { data: { confirmation } });
    return data;
  },
};

export const notificationService = {
  async list(unreadOnly = false) {
    const { data } = await api.get('/api/notifications', { params: { unread_only: unreadOnly } });
    return data;
  },
  async markRead(id) {
    const { data } = await api.patch(`/api/notifications/${id}/read`);
    return data;
  },
  async markAllRead() {
    const { data } = await api.post('/api/notifications/read-all');
    return data;
  },
  async deleteOne(id) {
    const { data } = await api.delete(`/api/notifications/${id}`);
    return data;
  },
  async clearAll() {
    const { data } = await api.delete('/api/notifications');
    return data;
  },
};

export const supportService = {
  async list() {
    const { data } = await api.get('/api/support');
    return data;
  },
  async submit(payload) {
    const { data } = await api.post('/api/support', payload);
    return data;
  },
};
