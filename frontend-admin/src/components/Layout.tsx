import { useQuery } from '@tanstack/react-query'
import {
  BarChart3,
  ClipboardList,
  HardDrive,
  History,
  LogOut,
  Users,
} from 'lucide-react'
import { Link, NavLink, Navigate, Outlet, useNavigate } from 'react-router-dom'
import { getMe } from '../api/client'

const NAV = [
  { to: '/dashboard', icon: BarChart3, label: '대시보드' },
  { to: '/assets', icon: HardDrive, label: '자산' },
  { to: '/employees', icon: Users, label: '직원' },
  { to: '/inventory', icon: ClipboardList, label: '실사' },
  { to: '/audit-logs', icon: History, label: '활동 로그' },
]

export function Layout() {
  const navigate = useNavigate()
  const { data: me, isLoading, isError } = useQuery({
    queryKey: ['me'],
    queryFn: getMe,
    retry: false,
  })

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-gray-400">로딩 중...</p>
      </div>
    )
  }

  if (isError || !me) {
    return <Navigate to="/login" replace />
  }

  if (!me.is_admin) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-red-600">관리자 권한이 필요합니다.</p>
      </div>
    )
  }

  function logout() {
    sessionStorage.removeItem('access_token')
    sessionStorage.removeItem('refresh_token')
    navigate('/login')
  }

  return (
    <div className="flex min-h-screen">
      {/* Sidebar */}
      <aside className="w-56 bg-gray-900 text-white flex flex-col">
        <Link to="/dashboard" className="px-5 py-4 border-b border-gray-700">
          <span className="text-lg font-bold tracking-tight">ZeroSet</span>
          <span className="ml-2 text-xs text-gray-400">관리자</span>
        </Link>

        <nav className="flex-1 py-4 space-y-1 px-2">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-600 text-white'
                    : 'text-gray-300 hover:bg-gray-800 hover:text-white'
                }`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-gray-700">
          <p className="text-xs text-gray-400 truncate">{me.name}</p>
          <p className="text-xs text-gray-500 truncate">{me.email}</p>
          <button
            onClick={logout}
            className="mt-2 flex items-center gap-2 text-xs text-gray-400 hover:text-white transition-colors"
          >
            <LogOut size={12} /> 로그아웃
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
