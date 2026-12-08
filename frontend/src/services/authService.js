import api from './api';

export const authService = {
  async signUp(payload) {
    const { data } = await api.post('/api/auth/signup', payload);
    return data;
  },

  async signIn(payload) {
    const { data } = await api.post('/api/auth/signin', payload);
    return data;
  },

  async logout() {
    const { data } = await api.post('/api/auth/logout');
    return data;
  },

  async getMe() {
    const { data } = await api.get('/api/auth/me');
    return data;
  },

  async updateMe(payload) {
    const { data } = await api.patch('/api/auth/me', payload);
    return data;
  },

  async forgotPassword(email) {
    const { data } = await api.post('/api/auth/forgot-password', { email });
    return data;
  },

  async resetPassword(payload) {
    const { data } = await api.post('/api/auth/reset-password', payload);
    return data;
  },

  async getGoogleLoginUrl() {
    const { data } = await api.get('/api/auth/google/login');
    return data;
  },
};
