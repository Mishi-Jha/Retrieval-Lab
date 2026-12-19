// Small fetch wrapper around the FastAPI backend. Errors carry the server's `detail` message.

// In development the Vite proxy forwards /api to the local backend. In production (e.g. Vercel)
// set VITE_API_URL to the backend's public URL, such as https://<user>-retrieval-lab.hf.space
const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(path, { method = 'GET', body, form } = {}) {
  const options = { method, headers: {} }
  if (form) {
    options.body = form
  } else if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(body)
  }

  let response
  try {
    response = await fetch(`${API_BASE}/api${path}`, options)
  } catch {
    throw new ApiError(
      API_BASE
        ? 'Cannot reach the backend. It may be starting up: wait a minute and retry.'
        : 'Cannot reach the backend. Is the API server running on port 8000?',
      0,
    )
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(formatDetail(data?.detail) || `Request failed (${response.status})`, response.status)
  }
  return data
}

function formatDetail(detail) {
  if (!detail) return ''
  if (typeof detail === 'string') return detail
  // FastAPI validation errors: [{loc: [...], msg: "..."}]
  if (Array.isArray(detail)) {
    return detail.map((d) => `${d.loc?.slice(1).join('.') || 'request'}: ${d.msg}`).join('; ')
  }
  return JSON.stringify(detail)
}

export const api = {
  options: () => request('/options'),

  listDocuments: () => request('/documents'),
  getDocument: (id) => request(`/documents/${id}`),
  uploadDocument: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/documents', { method: 'POST', form })
  },
  deleteDocument: (id) => request(`/documents/${id}`, { method: 'DELETE' }),

  listIndexes: () => request('/indexes'),
  createIndex: (body) => request('/indexes', { method: 'POST', body }),
  deleteIndex: (id) => request(`/indexes/${id}`, { method: 'DELETE' }),
  listChunks: (id, { documentId, limit = 50, offset = 0 } = {}) => {
    const params = new URLSearchParams({ limit, offset })
    if (documentId) params.set('document_id', documentId)
    return request(`/indexes/${id}/chunks?${params}`)
  },

  search: (body) => request('/search', { method: 'POST', body }),

  listTestSets: () => request('/test-sets'),
  getTestSet: (id) => request(`/test-sets/${id}`),
  createTestSet: (body) => request('/test-sets', { method: 'POST', body }),
  deleteTestSet: (id) => request(`/test-sets/${id}`, { method: 'DELETE' }),
  addTestQuery: (id, body) => request(`/test-sets/${id}/queries`, { method: 'POST', body }),
  deleteTestQuery: (id, queryId) => request(`/test-sets/${id}/queries/${queryId}`, { method: 'DELETE' }),

  listExperiments: (testSetId) => request(`/experiments${testSetId ? `?test_set_id=${testSetId}` : ''}`),
  getExperiment: (id) => request(`/experiments/${id}`),
  runExperiments: (body) => request('/experiments/batch', { method: 'POST', body }),
  deleteExperiment: (id) => request(`/experiments/${id}`, { method: 'DELETE' }),
}
