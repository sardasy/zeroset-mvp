import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { listAuditLogs, type AuditLogEntry } from '../api/client'
import { formatDateTime } from '../utils/date'

const EVENT_OPTIONS = [
  { value: '', label: '전체' },
  { value: 'assignment.assigned', label: '인수' },
  { value: 'assignment.returned', label: '반납' },
  { value: 'assignment.moved', label: '이동' },
  { value: 'assignment.cancelled', label: '인수 취소' },
  { value: 'assignment.admin_voided', label: '관리자 무효화' },
  { value: 'asset.created', label: '자산 등록' },
  { value: 'asset.updated', label: '자산 수정' },
  { value: 'asset.qr_rotated', label: 'QR 재발급' },
  { value: 'auth.login', label: '로그인' },
  { value: 'auth.employee_created', label: '신규 직원' },
  { value: 'employee.sync', label: '직원 동기화' },
]

const EVENT_LABEL: Record<string, string> = Object.fromEntries(
  EVENT_OPTIONS.filter((o) => o.value).map((o) => [o.value, o.label]),
)

const TARGET_LABEL: Record<string, string> = {
  asset: '자산',
  employee: '직원',
  assignment: '인수증',
}

function LogRow({ log }: { log: AuditLogEntry }) {
  const label = EVENT_LABEL[log.event_type] ?? log.event_type
  const assetNo = log.payload?.asset_no as string | undefined
  const target = log.target_type ? (TARGET_LABEL[log.target_type] ?? log.target_type) : null

  return (
    <tr className="border-t border-gray-50 hover:bg-gray-50 text-sm">
      <td className="px-4 py-2.5 text-xs text-gray-500 whitespace-nowrap">
        {formatDateTime(log.occurred_at)}
      </td>
      <td className="px-4 py-2.5 text-gray-700 truncate max-w-[180px]">
        {log.actor_email ?? <span className="text-gray-400">시스템</span>}
      </td>
      <td className="px-4 py-2.5">
        <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600 whitespace-nowrap">
          {label}
        </span>
      </td>
      <td className="px-4 py-2.5 text-xs text-gray-500">
        {target && <span className="mr-1">{target}</span>}
        {log.target_id && <span className="font-mono text-gray-700">#{log.target_id}</span>}
        {assetNo && <span className="ml-1 font-mono text-gray-700">{assetNo}</span>}
      </td>
      <td className="px-4 py-2.5 text-xs text-gray-400 font-mono">{log.ip ?? '—'}</td>
    </tr>
  )
}

const PER_PAGE = 50

export function AuditLogsPage() {
  const [eventType, setEventType] = useState('')
  const [since, setSince] = useState('')
  const [until, setUntil] = useState('')
  const [page, setPage] = useState(1)

  const { data: logs = [], isFetching } = useQuery({
    queryKey: ['audit-logs', eventType, since, until, page],
    queryFn: () =>
      listAuditLogs({
        event_type: eventType || undefined,
        since: since || undefined,
        until: until || undefined,
        page,
        per_page: PER_PAGE,
      }),
    staleTime: 30_000,
  })

  function resetFilters() {
    setEventType('')
    setSince('')
    setUntil('')
    setPage(1)
  }

  return (
    <div className="p-6">
      <h1 className="text-xl font-bold text-gray-900 mb-5">활동 로그</h1>

      {/* Filters */}
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div>
          <label className="block text-xs text-gray-500 mb-1">이벤트 유형</label>
          <select
            value={eventType}
            onChange={(e) => { setEventType(e.target.value); setPage(1) }}
            className="rounded-lg border border-gray-200 px-3 py-1.5 text-sm text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {EVENT_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs text-gray-500 mb-1">시작일</label>
          <input
            type="date"
            value={since}
            onChange={(e) => { setSince(e.target.value); setPage(1) }}
            className="rounded-lg border border-gray-200 px-3 py-1.5 text-sm text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div>
          <label className="block text-xs text-gray-500 mb-1">종료일</label>
          <input
            type="date"
            value={until}
            onChange={(e) => { setUntil(e.target.value); setPage(1) }}
            className="rounded-lg border border-gray-200 px-3 py-1.5 text-sm text-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {(eventType || since || until) && (
          <button
            onClick={resetFilters}
            className="rounded-lg border border-gray-200 px-3 py-1.5 text-sm text-gray-500 hover:bg-gray-50"
          >
            초기화
          </button>
        )}

        {isFetching && (
          <span className="text-xs text-gray-400 self-end pb-2">로딩 중...</span>
        )}
      </div>

      {/* Table */}
      <div className="rounded-xl bg-white border border-gray-100 shadow-sm overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-gray-400 bg-gray-50">
              <th className="px-4 py-2.5 text-left font-medium">일시</th>
              <th className="px-4 py-2.5 text-left font-medium">액터</th>
              <th className="px-4 py-2.5 text-left font-medium">이벤트</th>
              <th className="px-4 py-2.5 text-left font-medium">대상</th>
              <th className="px-4 py-2.5 text-left font-medium">IP</th>
            </tr>
          </thead>
          <tbody>
            {logs.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-gray-400">
                  {isFetching ? '로딩 중...' : '활동 로그가 없습니다.'}
                </td>
              </tr>
            ) : (
              logs.map((log) => <LogRow key={log.id} log={log} />)
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="mt-4 flex items-center justify-between">
        <p className="text-xs text-gray-400">페이지 {page}</p>
        <div className="flex gap-2">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
            className="rounded-lg border border-gray-200 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            이전
          </button>
          <button
            disabled={logs.length < PER_PAGE}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-lg border border-gray-200 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            다음
          </button>
        </div>
      </div>
    </div>
  )
}
