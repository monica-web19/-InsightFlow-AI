import api from './api';

export const datasetService = {
  async listDatasets({ projectId = null, search = '' } = {}) {
    const params = {};
    if (projectId) params.project_id = projectId;
    if (search) params.search = search;
    const { data } = await api.get('/api/datasets', { params });
    return data;
  },

  async uploadDataset({ projectId, name = '', file, onProgress }) {
    const formData = new FormData();
    formData.append('project_id', String(projectId));
    if (name && name.trim()) {
      formData.append('name', name.trim());
    }
    formData.append('file', file);

    const { data } = await api.post('/api/datasets/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
      onUploadProgress: (evt) => {
        if (onProgress && evt.total) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      },
    });
    return data;
  },

  async getDatasetDetail(datasetId) {
    const { data } = await api.get(`/api/datasets/${datasetId}`);
    return data;
  },

  async previewDataset(datasetId, { page = 1, pageSize = 25, search = '', sortBy = '', sortDir = 'asc' } = {}) {
    const { data } = await api.get(`/api/datasets/${datasetId}/preview`, {
      params: {
        page,
        page_size: pageSize,
        search,
        sort_by: sortBy,
        sort_dir: sortDir,
      },
    });
    return data;
  },

  async renameDataset(datasetId, name) {
    const { data } = await api.patch(`/api/datasets/${datasetId}`, { name });
    return data;
  },

  async deleteDataset(datasetId) {
    const { data } = await api.delete(`/api/datasets/${datasetId}`);
    return data;
  },

  async downloadDataset(datasetId, filename, version = 'original') {
    const response = await api.get(`/api/datasets/${datasetId}/download`, {
      params: { version },
      responseType: 'blob',
      timeout: 120000,
    });
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', version === 'cleaned' ? `cleaned_${filename}` : filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },

  async inspectQuality(datasetId) {
    const { data } = await api.get(`/api/datasets/${datasetId}/quality`);
    return data;
  },

  async applyCleaning(datasetId, payload) {
    const { data } = await api.post(`/api/datasets/${datasetId}/clean`, payload, {
      timeout: 120000,
    });
    return data;
  },
};
