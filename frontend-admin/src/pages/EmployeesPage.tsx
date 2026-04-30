import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw, Search } from 'lucide-react'
import { useState } from 'react'
import { getEmployeeAssets, listEmployees, syncEmployees, type Asset, type Employee } from '../api/client'

export function EmployeesPage() {
  const qc = useQueryClient()
  const [q, setQ] = useState('')
  const [expanded, setExpanded] = useState<number | null>(null)
  const [syncResult, setSyncResult] = useState<{ created: number; updated: number; deactivated: number } | null>(null)

  const { data: employees = [], isLoading } = useQuery({
    queryKey: ['employees', q],
    queryFn: () => listEmployees({ q: q || undefined }),
  })

  const { data: empAssets = [] } = useQuery({
    queryKey: ['employee-assets', expanded],
    queryFn: () => getEmployeeAssets(expanded!),
    enabled: expanded !== null,
  })

  const syncMut = useMutation({
    mutationFn: syncEmployees,
    onSuccess: (result) => {
      setSyncResult(result)
      qc.invalidateQueries({ queryKey: ['employees'] })
    },
  })

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-xl font-bold text-gray-900">직원 목록</h1>
        <button
          onClick={() => { setSyncResult(null); syncMut.mutate() }}
          disabled={syncMut.isPending}
          className="flex items-center gap-2 rounded-lg bg-green-600 px-3 py-2 text-sm text-white hover:bg-green-700 disabled:opacity-50"
        >
          <RefreshCw size={14} className={syncMut.isPending ? 'animate-spin' : ''} />
          네이버웍스 동기화
        </button>
      </div>

      {syncResult && (
        <div className="mb-4 rounded-lg border border-green-200 bg-green-50 px-4 py-2 text-sm text-green-800">
          동기화 완료 — 신규: {syncResult.created} · 업데이트: {syncResult.updated} · 비활성화: {syncResult.deactivated}
        </div>
      )}

      <div className="mb-4 relative">
        <Search size={14} className="absolute left-3 top-2.5 text-gray-400" />
        <input
          type="text"
          placeholder="이름 / 이메일 검색"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="pl-8 pr-3 py-2 rounded-lg border border-gray-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400 w-64"
        />
      </div>

      <div className="rounded-xl bg-white border border-gray-100 shadow-sm overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-gray-400 bg-gray-50 border-b border-gray-100">
              <th className="px-5 py-3 text-left font-medium">이름</th>
              <th className="px-5 py-3 text-left font-medium">이메일</th>
              <th className="px-5 py-3 text-left font-medium">부서</th>
              <th className="px-5 py-3 text-left font-medium">권한</th>
              <th className="px-5 py-3 text-left font-medium">상태</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={5} className="px-5 py-10 text-center text-gray-400">불러오는 중...</td>
              </tr>
            ) : employees.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-5 py-10 text-center text-gray-400">직원이 없습니다</td>
              </tr>
            ) : (
              employees.map((emp: Employee) => (
                <>
                  <tr
                    key={emp.id}
                    onClick={() => setExpanded(expanded === emp.id ? null : emp.id)}
                    className="border-t border-gray-50 hover:bg-gray-50 cursor-pointer"
                  >
                    <td className="px-5 py-3 font-medium text-gray-800">{emp.name}</td>
                    <td className="px-5 py-3 text-gray-500">{emp.email}</td>
                    <td className="px-5 py-3 text-gray-500">{emp.department ?? '—'}</td>
                    <td className="px-5 py-3">
                      {emp.role === 'admin' ? (
                        <span className="rounded-full bg-blue-100 text-blue-700 px-2 py-0.5 text-xs font-medium">관리자</span>
                      ) : (
                        <span className="rounded-full bg-gray-100 text-gray-600 px-2 py-0.5 text-xs font-medium">일반</span>
                      )}
                    </td>
                    <td className="px-5 py-3">
                      {emp.is_active ? (
                        <span className="rounded-full bg-green-100 text-green-700 px-2 py-0.5 text-xs">활성</span>
                      ) : (
                        <span className="rounded-full bg-gray-100 text-gray-400 px-2 py-0.5 text-xs">비활성</span>
                      )}
                    </td>
                  </tr>
                  {expanded === emp.id && (
                    <tr key={`${emp.id}-assets`} className="bg-blue-50">
                      <td colSpan={5} className="px-8 py-3">
                        <p className="text-xs font-medium text-gray-500 mb-2">보유 자산</p>
                        {empAssets.length === 0 ? (
                          <p className="text-xs text-gray-400">보유 자산 없음</p>
                        ) : (
                          <ul className="space-y-1">
                            {empAssets.map((a: Asset) => (
                              <li key={a.id} className="text-xs text-gray-700">
                                <span className="font-mono">{a.asset_no}</span> — {a.model}
                                {a.location && <span className="text-gray-400"> · {a.location}</span>}
                              </li>
                            ))}
                          </ul>
                        )}
                      </td>
                    </tr>
                  )}
                </>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
