import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  type AssetDetail,
  assignAsset,
  getActiveAudit,
  getAssetByToken,
  getMe,
  moveAsset,
  returnAsset,
} from '../api/client'

const CATEGORY_LABEL: Record<string, string> = {
  pc: 'PC',
  notebook: '노트북',
  monitor: '모니터',
  printer: '프린터',
}

const STATUS_LABEL: Record<string, string> = {
  available: '미할당',
  assigned: '사용 중',
  maintenance: '수리 중',
  retired: '폐기됨',
}

const STATUS_COLOR: Record<string, string> = {
  available: 'bg-green-100 text-green-800',
  assigned: 'bg-blue-100 text-blue-800',
  maintenance: 'bg-yellow-100 text-yellow-800',
  retired: 'bg-gray-100 text-gray-600',
}

function InfoRow({ label, value }: { label: string; value: string | null | undefined }) {
  if (!value) return null
  return (
    <div className="flex justify-between py-2 border-b border-gray-100 last:border-0">
      <span className="text-sm text-gray-500">{label}</span>
      <span className="text-sm font-medium text-gray-800">{value}</span>
    </div>
  )
}

function ActionSection({ asset, myId }: { asset: AssetDetail; myId: number }) {
  const qc = useQueryClient()
  const [showMove, setShowMove] = useState(false)
  const [location, setLocation] = useState('')
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const token = asset.qr_token
  const invalidate = () => qc.invalidateQueries({ queryKey: ['asset', token] })

  const onSuccess = (msg: string) => {
    setFeedback({ type: 'ok', msg })
    setShowMove(false)
    invalidate()
  }
  const onError = () => setFeedback({ type: 'err', msg: '요청에 실패했습니다. 다시 시도해주세요.' })

  const assignMut = useMutation({
    mutationFn: () => assignAsset(token),
    onSuccess: () => onSuccess('인수 완료됐습니다.'),
    onError,
  })

  const returnMut = useMutation({
    mutationFn: () => returnAsset(token),
    onSuccess: () => onSuccess('반납 완료됐습니다.'),
    onError,
  })

  const moveMut = useMutation({
    mutationFn: () => moveAsset(token, location),
    onSuccess: () => onSuccess(`위치가 "${location}"으로 변경됐습니다.`),
    onError,
  })

  const isLoading = assignMut.isPending || returnMut.isPending || moveMut.isPending
  const isMine = asset.current_holder?.id === myId

  return (
    <div className="mt-4 flex flex-col gap-3">
      {feedback && (
        <div
          className={`rounded-lg px-4 py-3 text-sm ${
            feedback.type === 'ok'
              ? 'bg-green-50 text-green-800 border border-green-200'
              : 'bg-red-50 text-red-700 border border-red-200'
          }`}
        >
          {feedback.msg}
        </div>
      )}

      {asset.status === 'available' && (
        <button
          onClick={() => { setFeedback(null); assignMut.mutate() }}
          disabled={isLoading}
          className="w-full rounded-xl bg-blue-600 py-3 text-white font-semibold shadow hover:bg-blue-700 disabled:opacity-50"
        >
          {assignMut.isPending ? '처리 중...' : '이 자산 인수하기'}
        </button>
      )}

      {asset.status === 'assigned' && isMine && (
        <>
          <button
            onClick={() => { setFeedback(null); returnMut.mutate() }}
            disabled={isLoading}
            className="w-full rounded-xl bg-gray-700 py-3 text-white font-semibold shadow hover:bg-gray-800 disabled:opacity-50"
          >
            {returnMut.isPending ? '처리 중...' : '반납하기'}
          </button>

          {!showMove ? (
            <button
              onClick={() => { setFeedback(null); setShowMove(true) }}
              disabled={isLoading}
              className="w-full rounded-xl border border-blue-300 py-3 text-blue-700 font-semibold hover:bg-blue-50 disabled:opacity-50"
            >
              위치 이동
            </button>
          ) : (
            <div className="flex flex-col gap-2">
              <input
                type="text"
                placeholder="예: 본사 3층 회의실"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
              />
              <div className="flex gap-2">
                <button
                  onClick={() => moveMut.mutate()}
                  disabled={!location.trim() || isLoading}
                  className="flex-1 rounded-xl bg-blue-600 py-2 text-white text-sm font-semibold disabled:opacity-50"
                >
                  {moveMut.isPending ? '처리 중...' : '확인'}
                </button>
                <button
                  onClick={() => { setShowMove(false); setLocation('') }}
                  className="flex-1 rounded-xl border border-gray-300 py-2 text-gray-600 text-sm"
                >
                  취소
                </button>
              </div>
            </div>
          )}
        </>
      )}

      {asset.status === 'assigned' && !isMine && asset.current_holder && (
        <div className="rounded-lg bg-yellow-50 border border-yellow-200 px-4 py-3 text-sm text-yellow-800">
          이 자산은 <strong>{asset.current_holder.name}</strong>님이 사용 중입니다.
        </div>
      )}

      {(asset.status === 'maintenance' || asset.status === 'retired') && (
        <div className="rounded-lg bg-gray-100 px-4 py-3 text-sm text-gray-600">
          이 자산은 현재 액션을 취할 수 없습니다. ({STATUS_LABEL[asset.status]})
        </div>
      )}
    </div>
  )
}

export function AssetPage() {
  const { token } = useParams<{ token: string }>()
  const navigate = useNavigate()

  const assetQuery = useQuery({
    queryKey: ['asset', token],
    queryFn: () => getAssetByToken(token!),
    enabled: Boolean(token),
  })

  const meQuery = useQuery({
    queryKey: ['me'],
    queryFn: getMe,
  })

  const auditQuery = useQuery({
    queryKey: ['active-audit'],
    queryFn: getActiveAudit,
    enabled: assetQuery.isSuccess,
  })

  if (assetQuery.isLoading || meQuery.isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <p className="text-gray-500">불러오는 중...</p>
      </div>
    )
  }

  if (assetQuery.isError || !assetQuery.data) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-gray-50 px-4">
        <p className="text-gray-600">자산을 찾을 수 없습니다.</p>
        <button
          onClick={() => navigate('/')}
          className="rounded-xl bg-blue-600 px-6 py-2 text-white"
        >
          돌아가기
        </button>
      </div>
    )
  }

  const asset = assetQuery.data
  const myId = meQuery.data?.id ?? -1
  const activeAudit = auditQuery.data ?? null

  return (
    <div className="flex min-h-screen flex-col bg-gray-50">
      <header className="flex items-center gap-2 bg-blue-600 px-4 py-3 text-white shadow">
        <button onClick={() => navigate('/')} className="text-white text-lg">←</button>
        <h1 className="text-lg font-bold">자산 정보</h1>
      </header>

      <main className="flex-1 px-4 py-6 max-w-lg mx-auto w-full">
        {/* Asset card */}
        <div className="rounded-2xl bg-white shadow p-5 mb-4">
          <div className="flex items-start justify-between mb-3">
            <div>
              <p className="text-xs text-gray-400 uppercase tracking-wide">
                {CATEGORY_LABEL[asset.category]}
              </p>
              <h2 className="text-xl font-bold text-gray-900">{asset.asset_no}</h2>
              <p className="text-gray-600">{asset.model}</p>
            </div>
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${STATUS_COLOR[asset.status]}`}
            >
              {STATUS_LABEL[asset.status]}
            </span>
          </div>

          <div className="mt-3">
            <InfoRow label="시리얼" value={asset.serial} />
            <InfoRow label="위치" value={asset.location} />
            <InfoRow label="구매일" value={asset.purchased_at} />
          </div>
        </div>

        {/* Inventory audit scan indicator */}
        {activeAudit && (
          <div className="rounded-2xl bg-amber-50 border border-amber-200 px-4 py-3 mb-4 flex items-center gap-3">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-amber-400 shrink-0" />
            <div>
              <p className="text-sm font-medium text-amber-800">실사 스캔 기록됨</p>
              <p className="text-xs text-amber-600">{activeAudit.name} 실사 진행 중</p>
            </div>
          </div>
        )}

        {/* Holder card */}
        {asset.current_holder && (
          <div className="rounded-2xl bg-white shadow p-5 mb-4">
            <p className="text-xs text-gray-400 mb-2">현재 사용자</p>
            <p className="font-semibold text-gray-800">{asset.current_holder.name}</p>
            <p className="text-sm text-gray-500">{asset.current_holder.department}</p>
            <p className="text-sm text-gray-400">{asset.current_holder.email}</p>
          </div>
        )}

        {/* Actions */}
        {meQuery.data && <ActionSection asset={asset} myId={myId} />}
      </main>
    </div>
  )
}
