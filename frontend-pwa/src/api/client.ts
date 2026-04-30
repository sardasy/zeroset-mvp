import axios from 'axios'

export const api = axios.create({ baseURL: '/api/v1' })

// Attach access token to every request
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Auto-refresh on 401; redirect to NW login if refresh fails
api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config as typeof error.config & { _retry?: boolean }
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      const refresh = sessionStorage.getItem('refresh_token')
      if (refresh) {
        try {
          const { data } = await axios.post('/api/v1/auth/refresh', { refresh_token: refresh })
          sessionStorage.setItem('access_token', data.access_token)
          sessionStorage.setItem('refresh_token', data.refresh_token)
          original.headers.Authorization = `Bearer ${data.access_token}`
          return api(original)
        } catch {
          // fall through to login redirect
        }
      }
      sessionStorage.setItem('after_login', window.location.pathname)
      sessionStorage.removeItem('access_token')
      sessionStorage.removeItem('refresh_token')
      window.location.href = '/api/v1/auth/nw/login?next=pwa'
    }
    return Promise.reject(error)
  },
)

export interface InventoryAudit {
  id: number
  name: string
  status: 'open' | 'closed'
  started_at: string
}

// ─── Types ────────────────────────────────────────────────────────────────────

export type AssetCategory = 'pc' | 'notebook' | 'monitor' | 'printer'
export type AssetStatus = 'available' | 'assigned' | 'maintenance' | 'retired'

export interface Holder {
  id: number
  name: string
  email: string
  department: string | null
}

export interface AssetDetail {
  id: number
  asset_no: string
  qr_token: string
  category: AssetCategory
  model: string
  serial: string | null
  status: AssetStatus
  location: string | null
  purchased_at: string | null
  photo_url: string | null
  current_holder: Holder | null
}

export interface Me {
  id: number
  email: string
  name: string
  department: string
  role: string
  is_admin: boolean
}

// ─── API calls ────────────────────────────────────────────────────────────────

export const getMe = () => api.get<Me>('/auth/me').then((r) => r.data)

export const getAssetByToken = (token: string) =>
  api.get<AssetDetail>(`/assets/by-token/${token}`).then((r) => r.data)

export const assignAsset = (qr_token: string) =>
  api.post('/assignments/assign', { qr_token }).then((r) => r.data)

export const returnAsset = (qr_token: string, note?: string) =>
  api.post('/assignments/return', { qr_token, note }).then((r) => r.data)

export const moveAsset = (qr_token: string, location: string) =>
  api.post('/assignments/move', { qr_token, location }).then((r) => r.data)

export const getActiveAudit = () =>
  api.get<InventoryAudit | null>('/inventory/audits/active').then((r) => r.data)
