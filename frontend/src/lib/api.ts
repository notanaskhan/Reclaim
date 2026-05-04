import axios from 'axios'
import { parseAuditTrailResponse, parsePriorAuthDetailResponse } from './parseApi'
import type {
  AIAccuracyStats,
  AuditTrail,
  AuthorisationRecord,
  DashboardStats,
  DenialCode,
  DenialPatternEntry,
  HealthResponse,
  PriorAuthDetail,
  PriorAuthListItem,
  PriorAuthStatus,
  RequestInfoPayload,
  SubmitDecisionPayload,
  SubmitPriorAuthPayload,
  TrendPoint,
} from './types'

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
  timeout: 30_000,
})

api.interceptors.request.use((config) => {
  const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const detail = err.response?.data?.detail ?? err.message ?? 'Unknown error'
    return Promise.reject(new Error(String(detail)))
  },
)

// ─── Auth ─────────────────────────────────────────────────────────────────────

export interface AuthSession {
  access_token: string
  token_type: string
  user_id: string
  name: string
  role: string
  tenant_id: string
}

export const authApi = {
  login: async (email: string, password: string): Promise<AuthSession> => {
    const { data } = await api.post('/api/v1/auth/login', { email, password })
    return data as AuthSession
  },
}

// ─── Prior Auth ───────────────────────────────────────────────────────────────

export const priorAuthApi = {
  list: async (params?: {
    status?: PriorAuthStatus
    page?: number
    page_size?: number
    sort_by?: 'sla_deadline' | 'transaction_date' | 'priority'
  }): Promise<PriorAuthListItem[]> => {
    const { data } = await api.get('/api/v1/prior-auth/queue', { params })
    return data
  },

  get: async (id: string): Promise<PriorAuthDetail> => {
    const { data } = await api.get(`/api/v1/prior-auth/${id}`)
    return parsePriorAuthDetailResponse(data)
  },

  decide: async (id: string, payload: SubmitDecisionPayload): Promise<{ success: boolean; authorisation_number?: string }> => {
    const { data } = await api.post(`/api/v1/prior-auth/${id}/decide`, payload)
    return data
  },

  requestInfo: async (id: string, payload: RequestInfoPayload): Promise<{ success: boolean }> => {
    const { data } = await api.post(`/api/v1/prior-auth/${id}/request-info`, payload)
    return data
  },

  getAudit: async (id: string): Promise<AuditTrail> => {
    const { data } = await api.get(`/api/v1/prior-auth/${id}/audit`)
    return parseAuditTrailResponse(data)
  },

  submit: async (payload: SubmitPriorAuthPayload): Promise<{ id: string; status: string }> => {
    const { data } = await api.post('/api/v1/prior-auth/submit', payload)
    return data
  },

  parseXml: async (xml: string): Promise<{ payload: SubmitPriorAuthPayload; warnings: string[] }> => {
    const { data } = await api.post('/api/v1/prior-auth/parse-xml', { xml })
    return data
  },

  getDenialCodes: async (): Promise<DenialCode[]> => {
    const { data } = await api.get('/api/v1/prior-auth/denial-codes')
    return data
  },
}

// ─── Authorisations ───────────────────────────────────────────────────────────

export const authorisationsApi = {
  getByNumber: async (authNumber: string): Promise<AuthorisationRecord> => {
    const { data } = await api.get(`/api/v1/authorisations/${authNumber}`)
    return data
  },

  list: async (params?: { page?: number; page_size?: number }): Promise<AuthorisationRecord[]> => {
    const { data } = await api.get('/api/v1/authorisations', { params })
    return data
  },
}

// ─── Analytics ────────────────────────────────────────────────────────────────

export const analyticsApi = {
  dashboard: async (): Promise<DashboardStats> => {
    const { data } = await api.get('/api/v1/analytics/dashboard')
    return data
  },

  denialPatterns: async (): Promise<DenialPatternEntry[]> => {
    const { data } = await api.get('/api/v1/analytics/denial-patterns')
    return data
  },

  aiAccuracy: async (): Promise<AIAccuracyStats> => {
    const { data } = await api.get('/api/v1/analytics/ai-accuracy')
    return data
  },

  trends: async (days = 7): Promise<TrendPoint[]> => {
    const { data } = await api.get('/api/v1/analytics/trends', { params: { days } })
    return data
  },
}

// ─── System ───────────────────────────────────────────────────────────────────

export const systemApi = {
  health: async (): Promise<HealthResponse> => {
    const { data } = await api.get('/api/v1/health')
    return data
  },
}

// ─── Admin ────────────────────────────────────────────────────────────────────

export interface ShafafiyaStatus {
  status: 'connected' | 'disconnected' | 'error'
  last_polled_at: string | null
  transactions_today: number
  error_message: string | null
}

export const adminApi = {
  shafafiyaStatus: async (): Promise<ShafafiyaStatus> => {
    const { data } = await api.get('/api/v1/admin/shafafiya/status')
    return data
  },

  ingestCriteria: async (formData: FormData): Promise<{ success: boolean; ingested_count: number }> => {
    const { data } = await api.post('/api/v1/admin/criteria', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },

  updateBenefitSchedule: async (payload: unknown): Promise<{ success: boolean }> => {
    const { data } = await api.put('/api/v1/admin/benefit-schedules', payload)
    return data
  },
}
