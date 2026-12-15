import 'vite/modulepreload-polyfill'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import './index.css'
import App from './App.jsx'
import { AuthProvider } from './auth/AuthContext.jsx'
import ToastProvider from './components/ToastProvider.jsx'

const el = document.getElementById('root')

createRoot(el).render(
  <StrictMode>
    {/* Django serves the app under /app/, set on the page as data-basename */}
    <BrowserRouter basename={el.dataset.basename || '/'}>
      <AuthProvider>
        <ToastProvider>
          <App />
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
