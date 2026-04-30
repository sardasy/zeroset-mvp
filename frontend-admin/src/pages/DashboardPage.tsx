import { useQuery } from '@tanstack/react-query'
import { Cell, Pie, PieChart, Tooltip } from 'recharts'
import {
  getActiveAudit,
  getDashboard,
  getSyncStatus,
  listAuditLogs,
  listAssets,
  type Asset,
  type AuditLogEntry,
} from '../api/client'
import { formatDateTime, formatRelative } from '../utils/date'
import { useNavigate } from 'react-router-dom'

const STATUS_LABEL: Record<string, string> = {
  available: '미할당',
  assigned: '할당 중',
  maintenance: '수리 중',
  retired: '폐기',
}

const CATEGORY_LABEL: Record<string, string> = {
  pc: 'PC',
  notebook: '노트북',
  monitor: '모니터',
  printer: '프린터',
}

const STATUS_COLOR: Record<string, string> = {
  available: '#22c55e',
  assigned: '#3b82f6',
  maintenance: '#f59e0b',
  retired: '#9ca3af',
}

const CATEGORY_COLOR = ['#7C3AED', '#EC4899', '#3b82f6', '#10B981']

const EVENT_LABEL: Record<string, string> = {
  'assignment.assigned': '인수',
  'assignment.returned': '반납',
  'assignment.moved': '이동',
  'assignment.cancelled': '인수 취소',
  'assignment.admin_voided': '관리자 무효화',
  'asset.created': '자산 등록',
  'asset.updated': '자산 수정',
  'asset.qr_rotated': 'QR 재발급',
  'auth.login': '로그인',
  'auth.employee_created': '신규 직원',
  'employee.sync': '직원 동기화',
}

function StatCard({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="rounded-xl bg-white border border-gray-100 shadow-sm p-5">
      <p className="text-sm text-gray-500">{label}</p>
      <p className={`text-3xl font-bold mt-1 tabular-nums ${color}`}>{value.toLocaleString()}</p>
    </div>
  )
}

function AuditRow({ log }: { log: AuditLogEntry }) {
  const label = EVENT_LABEL[log.event_type] ?? log.event_type
  const asset = log.payload?.asset_no as string | undefined
  return (
    <li className="flex items-center justify-between py-2 border-b border-gray-50 last:border-0">
      <div className="flex items-center gap-3 min-w-0">
        <span className="shrink-0 rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600">{label}</span>
        <span className="truncate text-xs text-gray-500">
          {log.actor_email ?? '시스템'}
          {asset && <span className="ml-1 font-mono text-gray-700">{asset}</span>}
        </span>
      </div>
      <span className="ml-3 shrink-0 text-xs text-gray-400">{formatRelative(log.occurred_at)}</span>
    </li>
  )
}

export function DashboardPage() {
  const navigate = useNavigate()
  const { data: stats } = useQuery({ queryKey: ['dashboard'], queryFn: getDashboard })
  const { data: pagedAssets } = useQuery({
    queryKey: ['assets', '', '', '', 1],
    queryFn: () => listAssets({ page: 1, per_page: 10 }),
  })
  const { data: activeAudit } = useQuery({
    queryKey: ['inventory-active'],
    queryFn: getActiveAudit,
    refetchInterval: 30_000,
  })
  const { data: syncStatus } = useQuery({
    queryKey: ['sync-status'],
    queryFn: getSyncStatus,
    staleTime: 60_000,
  })
  const { data: recentLogs = [] } = useQuery({
    queryKey: ['audit-logs-recent'],
    queryFn: () => listAuditLogs({ per_page: 10 }),
    staleTime: 30_000,
  })

  const byStatus = stats?.by_status ?? {}
  const byCategory = stats?.by_category ?? {}

  const pieData = Object.entries(byCategory).map(([cat, cnt], i) => ({
    name: CATEGORY_LABEL[cat] ?? cat,
    value: cnt,
    color: CATEGORY_COLOR[i % CATEGORY_COLOR.length],
  }))

  const recent = pagedAssets?.items ?? []

  return (
    <div className="p-6">
      <h1 className="text-xl font-bold text-gray-900 mb-5">대시보드</h1>

      {/* Inventory audit banner */}
      {activeAudit && (
        <div className="mb-5 flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-5 py-3">
          <div className="flex items-center gap-3">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-amber-400 animate-pulse" />
            <div>
              <p className="text-sm font-semibold text-amber-800">실사 진행 중: {activeAudit.name}</p>
              <p className="text-xs text-amber-600">
                시작: {formatDateTime(activeAudit.started_at)}
              </p>
            </div>
          </div>
          <button
            onClick={() => navigate('/inventory')}
            className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs text-amber-700 hover:bg-amber-50"
          >
            실사 현황 보기
          </button>
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 mb-6">
        <StatCard label="전체 자산" value={stats?.total ?? 0} color="text-gray-900" />
        <StatCard label="할당 중" value={byStatus.assigned ?? 0} color="text-blue-600" />
        <StatCard label="미할당" value={byStatus.available ?? 0} color="text-green-600" />
        <StatCard label="수리/폐기" value={(byStatus.maintenance ?? 0) + (byStatus.retired ?? 0)} color="text-amber-600" />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3 mb-6">
        {/* Category breakdown */}
        <div className="rounded-xl bg-white border border-gray-100 shadow-sm p-5">
          <p className="text-sm font-medium text-gray-700 mb-3">카테고리별</p>
          {pieData.length > 0 ? (
            <div className="flex items-center gap-4">
              <PieChart width={100} height={100}>
                <Pie data={pieData} cx={45} cy={45} innerRadius={28} outerRadius={45} dataKey="value" paddingAngle={2}>
                  {pieData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                </Pie>
                <Tooltip formatter={(v, n) => [v, n]} />
              </PieChart>
              <ul className="space-y-1">
                {pieData.map((d) => (
                  <li key={d.name} className="flex items-center gap-2 text-xs text-gray-600">
                    <span className="inline-block w-2.5 h-2.5 rounded-sm" style={{ background: d.color }} />
                    {d.name}: {d.value}
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <p className="text-sm text-gray-400">데이터 없음</p>
          )}
        </div>

        {/* Status breakdown */}
        <div className="rounded-xl bg-white border border-gray-100 shadow-sm p-5">
          <p className="text-sm font-medium text-gray-700 mb-3">상태별</p>
          <ul className="space-y-2">
            {Object.entries(byStatus).map(([s, cnt]) => (
              <li key={s} className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-2 text-gray-600">
                  <span className="inline-block w-2.5 h-2.5 rounded-full" style={{ background: STATUS_COLOR[s] ?? '#9ca3af' }} />
                  {STATUS_LABEL[s] ?? s}
                </span>
                <span className="font-medium text-gray-800">{cnt}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* NW sync status */}
        <div className="rounded-xl bg-white border border-gray-100 shadow-sm p-5">
          <p className="text-sm font-medium text-gray-700 mb-3">네이버웍스 동기화</p>
          {syncStatus?.last_synced_at ? (
            <div className="space-y-2">
              <p className="text-xs text-gray-500">
                마지막 동기화: <span className="text-gray-700">{formatDateTime(syncStatus.last_synced_at)}</span>
              </p>
              {syncStatus.last_result && (
                <div className="flex gap-3 text-xs">
                  <span className="text-green-700">+{syncStatus.last_result.created} 신규</span>
                  <span className="text-blue-700">↺{syncStatus.last_result.updated} 업데이트</span>
                  <span className="text-gray-400">-{syncStatus.last_result.deactivated} 비활성화</span>
                </div>
              )}
            </div>
          ) : (
            <p className="text-xs text-gray-400">동기화 이력 없음</p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Recent assets */}
        <div className="rounded-xl bg-white border border-gray-100 shadow-sm">
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
            <p className="text-sm font-medium text-gray-700">최근 등록 자산</p>
            <button onClick={() => navigate('/assets')} className="text-xs text-blue-600 hover:underline">
              전체 보기
            </button>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-xs text-gray-400 bg-gray-50">
                <th className="px-5 py-2 text-left font-medium">자산번호</th>
                <th className="px-5 py-2 text-left font-medium">모델</th>
                <th className="px-5 py-2 text-left font-medium">상태</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((a: Asset) => (
                <tr
                  key={a.id}
                  onClick={() => navigate(`/assets/${a.id}`)}
                  className="cursor-pointer hover:bg-gray-50 border-t border-gray-50"
                >
                  <td className="px-5 py-3 font-mono text-xs text-gray-700">{a.asset_no}</td>
                  <td className="px-5 py-3 text-gray-700 text-xs">{a.model}</td>
                  <td className="px-5 py-3">
                    <span className="rounded-full px-2 py-0.5 text-xs font-medium"
                      style={{ background: `${STATUS_COLOR[a.status]}20`, color: STATUS_COLOR[a.status] }}>
                      {STATUS_LABEL[a.status] ?? a.status}
                    </span>
                  </td>
                </tr>
              ))}
              {recent.length === 0 && (
                <tr>
                  <td colSpan={3} className="px-5 py-8 text-center text-gray-400">등록된 자산이 없습니다</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Recent activity */}
        <div className="rounded-xl bg-white border border-gray-100 shadow-sm">
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
            <p className="text-sm font-medium text-gray-700">최근 활동</p>
            <button onClick={() => navigate('/audit-logs')} className="text-xs text-blue-600 hover:underline">
              전체 보기
            </button>
          </div>
          <ul className="px-5 py-2">
            {recentLogs.length === 0 ? (
              <li className="py-6 text-center text-sm text-gray-400">활동 없음</li>
            ) : (
              recentLogs.map((log) => <AuditRow key={log.id} log={log} />)
            )}
          </ul>
        </div>
      </div>
    </div>
  )
}
