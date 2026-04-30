import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ClipboardList, X } from 'lucide-react'
import { useState } from 'react'
import {
  closeAudit,
  getAuditReport,
  getActiveAudit,
  listAudits,
  startAudit,
  type InventoryAudit,
} from '../api/client'

function AuditBadge({ status }: { status: InventoryAudit['status'] }) {
  return status === 'open' ? (
    <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700">진행 중</span>
  ) : (
    <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-500">완료</span>
  )
}

function ReportPanel({ auditId }: { auditId: number }) {
  const { data: report, isLoading } = useQuery({
    queryKey: ['audit-report', auditId],
    queryFn: () => getAuditReport(auditId),
  })

  if (isLoading) return <p className="text-xs text-gray-400 py-2">불러오는 중...</p>
  if (!report) return null

  return (
    <div className="mt-3 rounded-lg bg-gray-50 border border-gray-100 p-4">
      <div className="flex items-center gap-4 mb-3 text-sm">
        <span className="text-gray-600">스캔 완료: <strong className="text-green-700">{report.scanned_count}건</strong></span>
        <span className="text-gray-600">미스캔: <strong className="text-red-600">{report.unscanned.length}건</strong></span>
      </div>
      {report.unscanned.length > 0 && (
        <div className="max-h-48 overflow-y-auto">
          <p className="text-xs font-medium text-gray-500 mb-1">미스캔 자산</p>
          <ul className="space-y-1">
            {report.unscanned.map((a) => (
              <li key={a.id} className="text-xs text-gray-700">
                <span className="font-mono">{a.asset_no}</span> — {a.model}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export function InventoryPage() {
  const qc = useQueryClient()
  const [newName, setNewName] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [expandedId, setExpandedId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const { data: active } = useQuery({ queryKey: ['inventory-active'], queryFn: getActiveAudit })
  const { data: audits = [], isLoading } = useQuery({ queryKey: ['audits'], queryFn: listAudits })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['inventory-active'] })
    qc.invalidateQueries({ queryKey: ['audits'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const startMut = useMutation({
    mutationFn: () => startAudit(newName.trim()),
    onSuccess: () => { setNewName(''); setShowForm(false); setError(null); invalidate() },
    onError: (e: { response?: { data?: { detail?: string } } }) => {
      setError(e.response?.data?.detail ?? '실사 시작 실패')
    },
  })

  const closeMut = useMutation({
    mutationFn: (id: number) => closeAudit(id),
    onSuccess: () => { setError(null); invalidate() },
    onError: () => setError('실사 종료 실패'),
  })

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-xl font-bold text-gray-900">정기 실사</h1>
        {!active && (
          <button
            onClick={() => setShowForm(true)}
            className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-sm text-white hover:bg-blue-700"
          >
            <ClipboardList size={14} />
            새 실사 시작
          </button>
        )}
      </div>

      {error && (
        <div className="mb-4 flex items-center justify-between rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
          <button onClick={() => setError(null)}><X size={14} /></button>
        </div>
      )}

      {showForm && (
        <div className="mb-5 rounded-xl border border-blue-200 bg-blue-50 p-4">
          <p className="text-sm font-medium text-blue-800 mb-2">실사 이름을 입력하세요</p>
          <div className="flex gap-2">
            <input
              autoFocus
              type="text"
              placeholder="예: 2026년 1분기 실사"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && newName.trim() && startMut.mutate()}
              className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
            />
            <button
              onClick={() => startMut.mutate()}
              disabled={!newName.trim() || startMut.isPending}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {startMut.isPending ? '시작 중...' : '시작'}
            </button>
            <button
              onClick={() => { setShowForm(false); setNewName('') }}
              className="rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-600 hover:bg-gray-50"
            >
              취소
            </button>
          </div>
        </div>
      )}

      {/* Active audit highlight */}
      {active && (
        <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 p-5">
          <div className="flex items-start justify-between">
            <div className="flex items-center gap-3">
              <span className="inline-block h-3 w-3 rounded-full bg-amber-400 animate-pulse" />
              <div>
                <p className="font-semibold text-amber-800">{active.name}</p>
                <p className="text-xs text-amber-600 mt-0.5">
                  시작: {new Date(active.started_at).toLocaleString('ko-KR')}
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => setExpandedId(expandedId === active.id ? null : active.id)}
                className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs text-amber-700 hover:bg-amber-50"
              >
                {expandedId === active.id ? '현황 숨기기' : '현황 보기'}
              </button>
              <button
                onClick={() => closeMut.mutate(active.id)}
                disabled={closeMut.isPending}
                className="rounded-lg bg-gray-700 px-3 py-1.5 text-xs text-white hover:bg-gray-800 disabled:opacity-50"
              >
                {closeMut.isPending ? '종료 중...' : '실사 종료'}
              </button>
            </div>
          </div>
          {expandedId === active.id && <ReportPanel auditId={active.id} />}
        </div>
      )}

      {/* Audit history */}
      <div className="rounded-xl bg-white border border-gray-100 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-gray-100">
          <p className="text-sm font-medium text-gray-700">실사 이력</p>
        </div>
        {isLoading ? (
          <p className="px-5 py-8 text-center text-gray-400 text-sm">불러오는 중...</p>
        ) : audits.length === 0 ? (
          <p className="px-5 py-8 text-center text-gray-400 text-sm">실사 이력이 없습니다</p>
        ) : (
          <ul className="divide-y divide-gray-50">
            {audits.map((a) => (
              <li key={a.id}>
                <button
                  className="w-full flex items-center justify-between px-5 py-3 hover:bg-gray-50 text-left"
                  onClick={() => setExpandedId(expandedId === a.id ? null : a.id)}
                >
                  <div>
                    <span className="text-sm font-medium text-gray-800">{a.name}</span>
                    <span className="ml-3 text-xs text-gray-400">
                      {new Date(a.started_at).toLocaleDateString('ko-KR')}
                      {a.ended_at && ` ~ ${new Date(a.ended_at).toLocaleDateString('ko-KR')}`}
                    </span>
                  </div>
                  <AuditBadge status={a.status} />
                </button>
                {expandedId === a.id && (
                  <div className="px-5 pb-4">
                    <ReportPanel auditId={a.id} />
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
