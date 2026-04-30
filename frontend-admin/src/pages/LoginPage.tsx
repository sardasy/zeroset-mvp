export function LoginPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <div className="w-full max-w-sm rounded-2xl bg-white shadow-md p-8 text-center">
        <h1 className="text-2xl font-bold text-gray-900 mb-1">ZeroSet</h1>
        <p className="text-sm text-gray-500 mb-8">IT 자산 관리 시스템</p>

        <a
          href="/api/v1/auth/nw/login?next=admin"
          className="flex items-center justify-center gap-3 w-full rounded-xl bg-green-500 hover:bg-green-600 py-3 text-white font-semibold text-sm transition-colors shadow"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2C6.477 2 2 6.477 2 12s4.477 10 10 10 10-4.477 10-10S17.523 2 12 2zm4.5 7.5h-2.25v1.5h2.25v1.5h-2.25v1.5H16.5v1.5h-4.5v-7.5h4.5v1.5zm-6 6H9l-1.5-2.25L6 15.5H4.5l2.25-3.75L4.5 8h1.5l1.5 2.25L9 8h1.5l-2.25 3.75L10.5 15.5z" />
          </svg>
          네이버웍스로 로그인
        </a>

        <p className="mt-6 text-xs text-gray-400">관리자 계정으로만 접근 가능합니다</p>
      </div>
    </div>
  )
}
