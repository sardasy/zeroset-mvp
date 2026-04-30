import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api, type AssetDetail } from '../api/client'

const CATEGORY_LABEL: Record<string, string> = {
  pc: 'PC',
  notebook: '노트북',
  monitor: '모니터',
  printer: '프린터',
}

export function MyAssetsPage() {
  const navigate = useNavigate()

  const { data: assets = [], isLoading } = useQuery({
    queryKey: ['my-assets'],
    queryFn: () => api.get<AssetDetail[]>('/employees/me/assets').then((r) => r.data),
  })

  return (
    <div className="flex min-h-screen flex-col bg-gray-50">
      <header className="flex items-center gap-2 bg-blue-600 px-4 py-3 text-white shadow">
        <button onClick={() => navigate('/')} className="text-white text-lg">←</button>
        <h1 className="text-lg font-bold">내 자산</h1>
      </header>

      <main className="flex-1 px-4 py-5 max-w-lg mx-auto w-full">
        {isLoading ? (
          <p className="text-center text-gray-400 py-10">불러오는 중...</p>
        ) : assets.length === 0 ? (
          <div className="text-center py-16">
            <p className="text-gray-400">현재 보유 중인 자산이 없습니다.</p>
            <button
              onClick={() => navigate('/')}
              className="mt-4 rounded-xl bg-blue-600 px-6 py-2 text-sm text-white"
            >
              QR 스캔하기
            </button>
          </div>
        ) : (
          <ul className="space-y-3">
            {assets.map((a) => (
              <li
                key={a.id}
                onClick={() => navigate(`/a/${a.qr_token}`)}
                className="rounded-2xl bg-white shadow p-4 cursor-pointer active:scale-95 transition-transform"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-xs text-gray-400 uppercase tracking-wide">
                      {CATEGORY_LABEL[a.category] ?? a.category}
                    </p>
                    <p className="font-bold text-gray-900">{a.asset_no}</p>
                    <p className="text-sm text-gray-600">{a.model}</p>
                  </div>
                  <span className="rounded-full bg-blue-100 text-blue-700 px-2.5 py-1 text-xs font-medium">
                    사용 중
                  </span>
                </div>
                {a.location && (
                  <p className="mt-1.5 text-xs text-gray-400">📍 {a.location}</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </main>
    </div>
  )
}
