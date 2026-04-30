import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'

export function AuthCallback() {
  const navigate = useNavigate()

  useEffect(() => {
    const hash = window.location.hash.slice(1)
    const params = new URLSearchParams(hash)
    const access = params.get('access')
    const refresh = params.get('refresh')

    if (access && refresh) {
      sessionStorage.setItem('access_token', access)
      sessionStorage.setItem('refresh_token', refresh)
      const raw = sessionStorage.getItem('after_login') || '/'
      sessionStorage.removeItem('after_login')
      // Guard against open redirect: only allow same-origin relative paths
      const next = /^\/[^/\\]/.test(raw) || raw === '/' ? raw : '/'
      navigate(next, { replace: true })
    } else {
      navigate('/', { replace: true })
    }
  }, [navigate])

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <p className="text-gray-500">로그인 처리 중...</p>
    </div>
  )
}
