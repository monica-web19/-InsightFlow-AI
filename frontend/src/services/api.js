import axios from 'axios';

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const BASE_URL = RAW_BASE_URL;

if (import.meta.env.PROD && !BASE_URL) {
  // eslint-disable-next-line no-console
  console.error(
    '[InsightFlow AI] VITE_API_BASE_URL is not set in this production build. ' +
      'Set VITE_API_BASE_URL in Vercel Environment Variables to your Render backend URL and redeploy.',
  );
}

export const TOKEN_STORAGE_KEY = 'insightflow_access_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token, rememberMe = false) {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  if (rememberMe) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  }
}

export function clearStoredToken() {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  sessionStorage.removeItem(TOKEN_STORAGE_KEY);
}

const api = axios.create({
  baseURL: BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 90000,
});

api.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  if (config.data instanceof FormData) {
    delete config.headers['Content-Type'];
  }
  return config;
});

const RETRYABLE_STATUSES = new Set([502, 503, 504]);

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const config = error?.config;
    const method = (config?.method || '').toLowerCase();
    const status = error?.response?.status;
    const isTransientNetwork =
      !error?.response || error?.code === 'ECONNABORTED' || RETRYABLE_STATUSES.has(status);

    // Bounded retry for idempotent GET requests (handles Render cold starts / transient proxy drops)
    if (config && method === 'get' && isTransientNetwork && !config._skipRetry) {
      config._retryCount = (config._retryCount || 0) + 1;
      if (config._retryCount <= 2) {
        const delayMs = 1500 * config._retryCount;
        await new Promise((resolve) => setTimeout(resolve, delayMs));
        return api(config);
      }
    }

    if (status === 401 && getStoredToken()) {
      clearStoredToken();
      const path = window.location.pathname;
      if (!['/signin', '/signup', '/'].includes(path)) {
        window.location.href = '/signin';
      }
    }
    return Promise.reject(error);
  },
);

export function extractErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  if (error?.code === 'ECONNABORTED') {
    return 'Request timed out while waiting for the server. If the backend is waking from sleep, please retry in a few seconds.';
  }
  if (!error?.response && error?.message === 'Network Error') {
    return 'Unable to reach the backend server (Network Error). Verify backend availability, CORS origins, and VITE_API_BASE_URL.';
  }
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item) => item.msg || String(item)).join(' ');
  }
  if (error?.message) return error.message;
  return fallback;
}

export async function checkBackendHealth() {
  const { data } = await api.get('/health', { timeout: 30000 });
  return data;
}

export default api;
