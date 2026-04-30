import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, Download, Plus, Search, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  downloadQrBatchPdf,
  importAssetsCsv,
  listAssets,
  triggerDownload,
  type Asset,
  type AssetCategory,
  type AssetStatus,
} from '../api/client'

const STATUS_LABEL: Record<string, string> = {
  available: '미할당',
  assigned: '할당 중',
  maintenance: '수리 중',
  retired: '폐기',
}
const STATUS_COLOR: Record<string, string> = {
  available: '#22c55e',
  assigned: '#3b82f6',
  maintenance: '#f59e0b',
  retired: '#9ca3af',
}
const CATEGORY_LABEL: Record<string, string> = {
  pc: 'PC',
  notebook: '노트북',
  monitor: '모니터',
  printer: '프린터',
}

const PER_PAGE = 50

export function AssetsPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)

  const [q, setQ] = useState('')
  const [category, setCategory] = useState<AssetCategory | ''>('')
  const [assetStatus, setAssetStatus] = useState<AssetStatus | ''>('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [importMsg, setImportMsg] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['assets', q, category, assetStatus, page],
    queryFn: () => listAssets({
      q: q || undefined,
      category: category || undefined,
      status: assetStatus || undefined,
      page,
      per_page: PER_PAGE,
      include_holder: true,
    }),
    placeholderData: (prev) => prev,
  })

  const assets = data?.items ?? []
  const total = data?.total ?? 0
  const totalPages = data?.totalPages ?? 1

  function resetPage() { setPage(1); setSelected(new Set()) }

  const batchPdfMut = useMutation({
    mutationFn: () => downloadQrBatchPdf([...selected]),
    onSuccess: (blob) => triggerDownload(blob, 'qr-labels.pdf'),
  })

  const importMut = useMutation({
    mutationFn: (file: File) => importAssetsCsv(file),
    onSuccess: (result) => {
      setImportMsg(`${result.created}건 등록 완료${result.failed.length > 0 ? `, ${result.failed.length}건 실패` : ''}`)
      qc.invalidateQueries({ queryKey: ['assets'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: () => setImportMsg('CSV 가져오기 실패'),
  })

  function toggleSelect(id: number) {
    setSelected((prev) => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  function toggleAll() {
    if (selected.size === assets.length) {
      setSelected(new Set())
    } else {
      setSelected(new Set(assets.map((a) => a.id)))
    }
  }

  function handleCsvFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setImportMsg(null)
    importMut.mutate(file)
    e.target.value = ''
  }

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-5">
        <div className="flex items-baseline gap-3">
          <h1 className="text-xl font-bold text-gray-900">자산 목록</h1>
          {total > 0 && (
            <span className="text-sm text-gray-400">총 {total.toLocaleString()}건</span>
          )}
        </div>
        <div className="flex gap-2">
          <input
            ref={fileRef}
            type="file"
            accept=".csv"
            className="hidden"
            onChange={handleCsvFile}
          />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={importMut.isPending}
            className="flex items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            <Upload size={14} />
            CSV 가져오기
          </button>
          <button
            onClick={() => navigate('/assets/new')}
            className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-sm text-white hover:bg-blue-700"
          >
            <Plus size={14} />
            새 자산 등록
          </button>
        </div>
      </div>

      {importMsg && (
        <div className="mb-4 rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-800">
          {importMsg}
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-4">
        <div className="relative">
          <Search size={14} className="absolute left-3 top-2.5 text-gray-400" />
          <input
            type="text"
            placeholder="자산번호 / 모델 / 시리얼 검색"
            value={q}
            onChange={(e) => { setQ(e.target.value); resetPage() }}
            className="pl-8 pr-3 py-2 rounded-lg border border-gray-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400 w-64"
          />
        </div>
        <select
          value={category}
          onChange={(e) => { setCategory(e.target.value as AssetCategory | ''); resetPage() }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
        >
          <option value="">전체 카테고리</option>
          {Object.entries(CATEGORY_LABEL).map(([v, l]) => (
            <option key={v} value={v}>{l}</option>
          ))}
        </select>
        <select
          value={assetStatus}
          onChange={(e) => { setAssetStatus(e.target.value as AssetStatus | ''); resetPage() }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
        >
          <option value="">전체 상태</option>
          {Object.entries(STATUS_LABEL).map(([v, l]) => (
            <option key={v} value={v}>{l}</option>
          ))}
        </select>
        {selected.size > 0 && (
          <button
            onClick={() => batchPdfMut.mutate()}
            disabled={batchPdfMut.isPending}
            className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Download size={14} />
            QR 라벨 PDF ({selected.size}건)
          </button>
        )}
      </div>

      {/* Table */}
      <div className="rounded-xl bg-white border border-gray-100 shadow-sm overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs text-gray-400 bg-gray-50 border-b border-gray-100">
              <th className="px-4 py-3 w-10">
                <input
                  type="checkbox"
                  checked={assets.length > 0 && selected.size === assets.length}
                  onChange={toggleAll}
                  className="rounded"
                />
              </th>
              <th className="px-4 py-3 text-left font-medium">자산번호</th>
              <th className="px-4 py-3 text-left font-medium">모델</th>
              <th className="px-4 py-3 text-left font-medium">카테고리</th>
              <th className="px-4 py-3 text-left font-medium">상태</th>
              <th className="px-4 py-3 text-left font-medium">보유자</th>
              <th className="px-4 py-3 text-left font-medium">위치</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-gray-400">불러오는 중...</td>
              </tr>
            ) : assets.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-gray-400">자산이 없습니다</td>
              </tr>
            ) : (
              assets.map((a: Asset) => (
                <tr
                  key={a.id}
                  className="border-t border-gray-50 hover:bg-gray-50 cursor-pointer"
                  onClick={() => navigate(`/assets/${a.id}`)}
                >
                  <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      checked={selected.has(a.id)}
                      onChange={() => toggleSelect(a.id)}
                      className="rounded"
                    />
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-700">{a.asset_no}</td>
                  <td className="px-4 py-3 text-gray-700">{a.model}</td>
                  <td className="px-4 py-3 text-gray-500">{CATEGORY_LABEL[a.category] ?? a.category}</td>
                  <td className="px-4 py-3">
                    <span
                      className="rounded-full px-2 py-0.5 text-xs font-medium"
                      style={{ background: `${STATUS_COLOR[a.status]}20`, color: STATUS_COLOR[a.status] }}
                    >
                      {STATUS_LABEL[a.status] ?? a.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {a.current_holder
                      ? <span>{a.current_holder.name}<span className="ml-1 text-xs text-gray-400">({a.current_holder.department ?? '-'})</span></span>
                      : <span className="text-gray-300">—</span>
                    }
                  </td>
                  <td className="px-4 py-3 text-gray-500">{a.location ?? '—'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between mt-4 text-sm text-gray-500">
          <span>{page} / {totalPages} 페이지</span>
          <div className="flex gap-1">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="flex items-center gap-1 rounded-lg border border-gray-200 px-3 py-1.5 hover:bg-gray-50 disabled:opacity-40"
            >
              <ChevronLeft size={14} /> 이전
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
              className="flex items-center gap-1 rounded-lg border border-gray-200 px-3 py-1.5 hover:bg-gray-50 disabled:opacity-40"
            >
              다음 <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
