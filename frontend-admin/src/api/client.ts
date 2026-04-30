import axios from 'axios'

export const api = axios.create({ baseURL: '/api/v1' })

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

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
          // fall through
        }
      }
      sessionStorage.removeItem('access_token')
      sessionStorage.removeItem('refresh_token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

// ─── Types ─────────────────────────────────────────────────────────────────

export type AssetCategory = 'pc' | 'notebook' | 'monitor' | 'printer'
export type AssetStatus = 'available' | 'assigned' | 'maintenance' | 'retired'

export interface Asset {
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
  created_at: string
  updated_at: string
  current_holder?: Holder | null
}

export interface Holder {
  id: number
  name: string
  email: string
  department: string | null
}

export interface HistoryItem {
  id: number
  action: 'assigned' | 'returned' | 'moved'
  location: string | null
  note: string | null
  occurred_at: string
  actor: Holder | null
  employee: Holder | null
}

export interface Employee {
  id: number
  nw_user_id: string
  email: string
  name: string
  department: string | null
  role: string
  is_active: boolean
  last_synced_at: string
  created_at: string
}

export interface DashboardStats {
  total: number
  by_status: Partial<Record<AssetStatus, number>>
  by_category: Partial<Record<AssetCategory, number>>
}

export interface PagedAssets {
  items: Asset[]
  total: number
  page: number
  totalPages: number
}

export interface InventoryAudit {
  id: number
  name: string
  status: 'open' | 'closed'
  started_by_id: number
  started_at: string
  ended_by_id: number | null
  ended_at: string | null
}

export interface Me {
  id: number
  email: string
  name: string
  department: string
  role: string
  is_admin: boolean
}

// ─── API calls ──────────────────────────────────────────────────────────────

export const getMe = () => api.get<Me>('/auth/me').then((r) => r.data)

export const getDashboard = () =>
  api.get<DashboardStats>('/stats/dashboard').then((r) => r.data)

export const listAssets = (params?: {
  q?: string
  category?: string
  status?: string
  page?: number
  per_page?: number
  include_holder?: boolean
  employee_id?: number
}): Promise<PagedAssets> =>
  api.get<Asset[]>('/assets', { params }).then((r) => ({
    items: r.data,
    total: parseInt(r.headers['x-total-count'] ?? '0', 10),
    page: parseInt(r.headers['x-page'] ?? '1', 10),
    totalPages: parseInt(r.headers['x-total-pages'] ?? '1', 10),
  }))

export const getAsset = (id: number) =>
  api.get<Asset>(`/assets/${id}`).then((r) => r.data)

export const createAsset = (data: {
  asset_no: string
  category: AssetCategory
  model: string
  serial?: string
  purchased_at?: string
  notes?: string
}) => api.post<Asset>('/assets', data).then((r) => r.data)

export const updateAsset = (
  id: number,
  data: Partial<{
    category: AssetCategory
    model: string
    serial: string | null
    status: AssetStatus
    location: string | null
    purchased_at: string | null
    notes: string | null
    photo_url: string | null
  }>,
) => api.patch<Asset>(`/assets/${id}`, data).then((r) => r.data)

export const getAssetHistory = (id: number) =>
  api.get<HistoryItem[]>(`/assets/${id}/history`).then((r) => r.data)

export const downloadQrPdf = (id: number) =>
  api.get(`/assets/${id}/qr.pdf`, { responseType: 'blob' }).then((r) => r.data as Blob)

export const downloadQrBatchPdf = (assetIds: number[]) =>
  api
    .post('/assets/qr-batch.pdf', { asset_ids: assetIds }, { responseType: 'blob' })
    .then((r) => r.data as Blob)

export const rotateQrToken = (id: number) =>
  api.post<Asset>(`/assets/${id}/qr-token/rotate`).then((r) => r.data)

export const importAssetsCsv = (file: File) => {
  const form = new FormData()
  form.append('file', file)
  return api
    .post<{ created: number; failed: { row: number; asset_no: string; error: string }[] }>(
      '/assets/import',
      form,
    )
    .then((r) => r.data)
}

export const listEmployees = (params?: { q?: string; department?: string; is_active?: boolean }) =>
  api.get<Employee[]>('/employees', { params }).then((r) => r.data)

export const getEmployee = (id: number) =>
  api.get<Employee>(`/employees/${id}`).then((r) => r.data)

export const getEmployeeAssets = (id: number) =>
  api.get<Asset[]>(`/employees/${id}/assets`).then((r) => r.data)

export const syncEmployees = () =>
  api.post<{ created: number; updated: number; deactivated: number }>('/employees/sync').then((r) => r.data)

export const getActiveAudit = () =>
  api.get<InventoryAudit | null>('/inventory/audits/active').then((r) => r.data)

export const listAudits = () =>
  api.get<InventoryAudit[]>('/inventory/audits').then((r) => r.data)

export const startAudit = (name: string) =>
  api.post<InventoryAudit>('/inventory/audits', { name }).then((r) => r.data)

export const closeAudit = (id: number) =>
  api.post<InventoryAudit>(`/inventory/audits/${id}/close`).then((r) => r.data)

export interface SyncStatus {
  last_synced_at: string | null
  last_result: { created: number; updated: number; deactivated: number } | null
}

export const getSyncStatus = () =>
  api.get<SyncStatus>('/employees/sync/status').then((r) => r.data)

export interface AuditLogEntry {
  id: number
  actor_id: number | null
  actor_email: string | null
  event_type: string
  target_type: string | null
  target_id: number | null
  payload: Record<string, unknown> | null
  ip: string | null
  occurred_at: string
}

export const listAuditLogs = (params?: {
  actor_id?: number
  event_type?: string
  since?: string
  until?: string
  page?: number
  per_page?: number
}) => api.get<AuditLogEntry[]>('/audit-logs', { params }).then((r) => r.data)

export interface AuditReport {
  audit: InventoryAudit
  scanned_count: number
  unscanned: Asset[]
}

export const getAuditReport = (id: number) =>
  api.get<AuditReport>(`/inventory/audits/${id}/report`).then((r) => r.data)

// ─── Helpers ────────────────────────────────────────────────────────────────

export function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
