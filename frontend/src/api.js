const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ""
export async function apiRequest(endpoint, options = {}) {
  const token = sessionStorage.getItem('medilens_access_token')
  const isFormData = options.body instanceof FormData

  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  })

  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    throw new Error(
      data.detail || data.message || `Request failed (${response.status})`
    )
  }

  return data
}

export const authAPI = {
  signup: (formData) =>
    apiRequest('/auth/signup', {
      method: 'POST',
      body: JSON.stringify(formData),
    }),

  login: (formData) =>
    apiRequest('/auth/login', {
      method: 'POST',
      body: JSON.stringify(formData),
    }),

  forgotPassword: (email) =>
    apiRequest('/auth/forgot-password', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),
}

export const reportsAPI = {
  getAll: () => apiRequest('/reports/'),

  getDetails: (reportId) =>
    apiRequest(`/reports/${reportId}`),

  upload: (file) => {
    const formData = new FormData()
    formData.append('file', file)

    return apiRequest('/reports/upload', {
      method: 'POST',
      body: formData,
    })
  },

  extractResults: (reportId) =>
    apiRequest(`/reports/${reportId}/extract-results`, {
      method: 'POST',
    }),

  interpret: (reportId) =>
    apiRequest(`/interpretation/reports/${reportId}`),

  download: (reportId) =>
    apiRequest(`/reports/${reportId}/download`),
}