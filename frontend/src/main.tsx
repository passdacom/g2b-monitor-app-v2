import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ThemeProvider } from './lib/theme'
import { ToastContainer } from './components/common/ToastContainer'
import App from './App'
import './styles/global.css'

const client = new QueryClient({ defaultOptions: { queries: { staleTime: 20000, retry: 1 } } })
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <ThemeProvider>
        <ToastContainer>
          <App />
        </ToastContainer>
      </ThemeProvider>
    </QueryClientProvider>
  </StrictMode>,
)
