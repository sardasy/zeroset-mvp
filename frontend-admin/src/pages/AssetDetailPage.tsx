import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  downloadQrPdf,
  getAsset,
  getAssetHistory,
  rotateQrToken,
  triggerDownload,
  updateAsset,
  type AssetStatus,
  type HistoryItem,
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
const ACTION_LABEL: Record<string, string> = {
  assigned: '인수',
  returned: '반납',
  moved: '이동',
}
const ACTION_COLOR: Record<string, string> = {
  assigned: 'bg-blue-100 text-blue-700',
  returned: 'bg-gray-100 text-gray-600',
  moved: 'bg-purple-100 text-purple-700',
}

export function AssetDetailPage() {
  const { id } = useParams<{ id: string }>()
  const assetId = Number(id)
  const navigate = useNavigate()
  const qc = useQueryClient()

  const [editStatus, setEditStatus] = useState(false)
  const [pendingStatus, setPendingStatus] = useState<AssetStatus | ''>('')
  const [rotateConfirm, setRotateConfirm] = useState(false)

  const { data: asset, isLoading } = useQuery({
    queryKey: ['asset', assetId],
    queryFn: () => getAsset(assetId),
    enabled: !isNaN(assetId),
  })

  const { data: history = [] } = useQuery({
    queryKey: ['asset-history', assetId],
    queryFn: () => getAssetHistory(assetId),
    enabled: !isNaN(assetId),
  })

  const updateMut = useMutation({
    mutationFn: (s: AssetStatus) => updateAsset(assetId, { status: s }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['asset', assetId] })
      qc.invalidateQueries({ queryKey: ['assets'] })
      setEditStatus(false)
    },
  })

  const pdfMut = useMutation({
    mutationFn: () => downloadQrPdf(assetId),
    onSuccess: (blob) => triggerDownload(blob, `${asset?.asset_no ?? assetId}.pdf`),
  })

  const rotateMut = useMutation({
    mutationFn: () => rotateQrToken(assetId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['asset', assetId] })
      setRotateConfirm(false)
    },
  })

  if (isLoading) {
    return <div className="p-6 text-gray-400">불러오는 중...</div>
  }
  if (!asset) {
    return <div className="p-6 text-red-500">자산을 찾을 수 없습니다</div>
  }

  return (
    <div className="p-6 max-w-2xl">
      <div className="flex items-center gap-3 mb-5">
        <button onClick={() => navigate('/assets')} className="text-gray-400 hover:text-gray-600">←</button>
        <h1 className="text-xl font-bold text-gray-900">{asset.asset_no}</h1>
        <span
          className="rounded-full px-2.5 py-0.5 text-xs font-medium"
          style={{ background: `${STATUS_COLOR[asset.status]}20`, color: STATUS_COLOR[asset.status] }}
        >
          {STATUS_LABEL[asset.status] ?? asset.status}
        </span>
      </div>

      {/* Info card */}
      <div className="rounded-xl bg-white border border-gray-100 shadow-sm p-5 mb-4">
        {asset.photo_url && (
          <img
            src={asset.photo_url}
            alt={asset.model}
            className="mb-4 h-40 w-full rounded-lg object-contain bg-gray-50"
          />
        )}
        <div className="grid grid-cols-2 gap-x-8 gap-y-3 text-sm">
          <Row label="모델" value={asset.model} />
          <Row label="카테고리" value={asset.category} />
          <Row label="시리얼" value={asset.serial ?? '—'} />
          <Row label="위치" value={asset.location ?? '—'} />
          <Row label="구매일" value={asset.purchased_at ?? '—'} />
          <Row label="QR 토큰" value={asset.qr_token} mono />
        </div>

        {asset.current_holder && (
          <div className="mt-4 pt-4 border-t border-gray-100">
            <p className="text-xs text-gray-400 mb-1">현재 보유자</p>
            <p className="text-sm font-medium text-gray-800">{asset.current_holder.name}</p>
            <p className="text-xs text-gray-500">{asset.current_holder.department} · {asset.current_holder.email}</p>
          </div>
        )}

        {/* Actions */}
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            onClick={() => pdfMut.mutate()}
            disabled={pdfMut.isPending}
            className="flex items-center gap-1.5 rounded-lg border border-gray-300 px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            <Download size={12} /> QR 라벨 PDF
          </button>

          {!editStatus ? (
            <button
              onClick={() => { setEditStatus(true); setPendingStatus(asset.status) }}
              className="rounded-lg border border-gray-300 px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-50"
            >
              상태 변경
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <select
                value={pendingStatus}
                onChange={(e) => setPendingStatus(e.target.value as AssetStatus)}
                className="rounded border border-gray-300 px-2 py-1 text-xs"
              >
                <option value="available">미할당</option>
                <option value="assigned">할당 중</option>
                <option value="maintenance">수리 중</option>
                <option value="retired">폐기</option>
              </select>
              <button
                onClick={() => pendingStatus && updateMut.mutate(pendingStatus)}
                disabled={updateMut.isPending || !pendingStatus}
                className="rounded-lg bg-blue-600 px-2.5 py-1 text-xs text-white disabled:opacity-50"
              >
                저장
              </button>
              <button onClick={() => setEditStatus(false)} className="text-xs text-gray-400">취소</button>
            </div>
          )}

          {!rotateConfirm ? (
            <button
              onClick={() => setRotateConfirm(true)}
              className="flex items-center gap-1.5 rounded-lg border border-red-200 px-3 py-1.5 text-xs text-red-600 hover:bg-red-50"
            >
              <RefreshCw size={12} /> QR 토큰 재발급
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <span className="text-xs text-red-600">기존 QR 라벨이 무효화됩니다. 계속할까요?</span>
              <button
                onClick={() => rotateMut.mutate()}
                disabled={rotateMut.isPending}
                className="rounded-lg bg-red-600 px-2.5 py-1 text-xs text-white disabled:opacity-50"
              >
                {rotateMut.isPending ? '처리 중...' : '재발급'}
              </button>
              <button onClick={() => setRotateConfirm(false)} className="text-xs text-gray-400">취소</button>
            </div>
          )}
        </div>
      </div>

      {/* History */}
      <div className="rounded-xl bg-white border border-gray-100 shadow-sm">
        <p className="px-5 py-4 border-b border-gray-100 text-sm font-medium text-gray-700">이력 타임라인</p>
        {history.length === 0 ? (
          <p className="px-5 py-8 text-sm text-gray-400">이력 없음</p>
        ) : (
          <ul className="divide-y divide-gray-50">
            {history.map((item: HistoryItem) => (
              <li key={item.id} className="px-5 py-3 flex items-start gap-3">
                <span className={`mt-0.5 rounded px-1.5 py-0.5 text-xs font-medium ${ACTION_COLOR[item.action]}`}>
                  {ACTION_LABEL[item.action] ?? item.action}
                </span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-gray-700">
                    {item.actor?.name ?? '?'}
                    {item.action === 'assigned' && item.employee && ` → ${item.employee.name}`}
                    {item.location && <span className="text-gray-500"> · {item.location}</span>}
                  </p>
                  {item.note && <p className="text-xs text-gray-400">{item.note}</p>}
                </div>
                <span className="text-xs text-gray-400 whitespace-nowrap">
                  {new Date(item.occurred_at).toLocaleString('ko-KR', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

function Row({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <>
      <div>
        <p className="text-xs text-gray-400">{label}</p>
        <p className={`text-sm text-gray-800 ${mono ? 'font-mono' : ''}`}>{value}</p>
      </div>
    </>
  )
}
