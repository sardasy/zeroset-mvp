import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AssetPage } from './pages/AssetPage'
import { AuthCallback } from './pages/AuthCallback'
import { MyAssetsPage } from './pages/MyAssetsPage'
import { ScanPage } from './pages/ScanPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<ScanPage />} />
          <Route path="/a/:token" element={<AssetPage />} />
          <Route path="/me/assets" element={<MyAssetsPage />} />
          <Route path="/auth/callback" element={<AuthCallback />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
