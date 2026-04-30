import { Html5Qrcode } from 'html5-qrcode'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

const SCANNER_ID = 'qr-scanner-box'

// Module-level promise ensures the previous scanner fully stops before the next one starts.
// This makes the hook safe under React 18 StrictMode's double-invoke of useEffect.
let pendingStop: Promise<void> = Promise.resolve()

function useQrScanner(onDecode: (text: string) => void): void {
  // Stable ref so the effect can always call the latest onDecode without re-running.
  const onDecodeRef = useRef(onDecode)
  onDecodeRef.current = onDecode
  const firedRef = useRef(false)

  useEffect(() => {
    let cancelled = false
    let scanner: Html5Qrcode | null = null

    const init = async () => {
      await pendingStop          // wait for any prior teardown to complete
      if (cancelled) return      // cleanup ran before we even started — bail

      scanner = new Html5Qrcode(SCANNER_ID)
      await scanner.start(
        { facingMode: 'environment' },
        {
          fps: 10,
          // Responsive: 80% of the smaller viewport edge instead of a fixed px value
          qrbox: (viewW, viewH) => {
            const edge = Math.round(Math.min(viewW, viewH) * 0.8)
            return { width: edge, height: edge }
          },
        },
        (text) => {
          if (!firedRef.current) {
            firedRef.current = true
            onDecodeRef.current(text)
          }
        },
        // Non-fatal scan errors: silent in prod, debug log in dev
        import.meta.env.DEV ? (msg) => console.debug('[QR]', msg) : () => {},
      )
    }

    init().catch(console.error)

    return () => {
      cancelled = true
      if (scanner) {
        const s = scanner
        scanner = null
        // Chain stop → clear; store promise so the next mount waits for it
        pendingStop = s
          .stop()
          .catch(() => {})
          .then(() => s.clear())
      }
    }
  }, []) // onDecode is accessed via ref — empty deps is intentional
}

// Defined at module scope so React never treats it as a new component type on re-render.
// Defining it inside ScanPage would cause unmount/remount on every ScanPage state change.
function QrScannerView({ onDecode }: { onDecode: (text: string) => void }) {
  useQrScanner(onDecode)
  return <div id={SCANNER_ID} className="h-full w-full" />
}

export function ScanPage() {
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const isLoggedIn = Boolean(sessionStorage.getItem('access_token'))

  const handleDecode = useCallback(
    (text: string) => {
      setError(null)

      // Primary: full URL format — https://…/a/{token}
      try {
        const url = new URL(text)
        const match = url.pathname.match(/^\/a\/([^/]+)$/)
        if (match) {
          navigate(`/a/${match[1]}`)
          return
        }
      } catch {
        // text is not a URL — fall through to raw token check
      }

      // Fallback: raw base64url token (printed on label or copied from URL)
      if (/^[A-Za-z0-9_-]{10,64}$/.test(text)) {
        navigate(`/a/${text}`)
        return
      }

      setError('ZeroSet 자산 QR이 아닙니다.')
    },
    [navigate], // navigate is stable in React Router v6
  )

  const handleLogin = () => {
    sessionStorage.setItem('after_login', window.location.pathname)
    window.location.href = '/api/v1/auth/nw/login?next=pwa'
  }

  return (
    <div className="flex min-h-screen flex-col bg-gray-50">
      <header className="flex items-center justify-between bg-blue-600 px-4 py-3 text-white shadow">
        <h1 className="text-lg font-bold">ZeroSet</h1>
        {isLoggedIn && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => navigate('/me/assets')}
              className="rounded bg-blue-500 px-3 py-1 text-sm hover:bg-blue-400"
            >
              내 자산
            </button>
            <button
              onClick={() => {
                sessionStorage.clear()
                window.location.reload()
              }}
              className="rounded bg-blue-500 px-3 py-1 text-sm hover:bg-blue-400"
            >
              로그아웃
            </button>
          </div>
        )}
      </header>

      <main className="flex flex-1 flex-col items-center px-4 py-8 gap-6">
        {isLoggedIn ? (
          <>
            <p className="text-center text-gray-600">자산의 QR 코드를 카메라에 비춰주세요</p>

            <div className="w-full max-w-sm overflow-hidden rounded-xl shadow-lg bg-black">
              <QrScannerView onDecode={handleDecode} />
            </div>

            {error && (
              <div className="w-full max-w-sm rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 border border-red-200">
                {error}
                <button
                  className="ml-2 underline"
                  onClick={() => {
                    setError(null)
                    window.location.reload()
                  }}
                >
                  다시 시도
                </button>
              </div>
            )}
          </>
        ) : (
          <div className="flex flex-col items-center gap-4 mt-8">
            <div className="w-16 h-16 bg-blue-100 rounded-full flex items-center justify-center text-3xl">
              📦
            </div>
            <h2 className="text-xl font-semibold text-gray-800">IT 자산 관리</h2>
            <p className="text-center text-gray-500 text-sm">
              네이버웍스 계정으로 로그인한 후
              <br />
              QR 코드를 스캔하세요
            </p>
            <button
              onClick={handleLogin}
              className="mt-4 rounded-xl bg-blue-600 px-8 py-3 text-white font-semibold shadow hover:bg-blue-700 active:bg-blue-800"
            >
              네이버웍스로 로그인
            </button>
          </div>
        )}
      </main>
    </div>
  )
}
