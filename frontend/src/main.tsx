/// <reference types="vite-plugin-pwa/client" />
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { MedicinesProvider } from './contexts/MedicinesContext'
import { ToastProvider } from './contexts/ToastContext'
import { IntakesProvider } from './contexts/IntakesContext'
import { ToastContainer } from './components/Toast/ToastContainer'
import { registerSW } from 'virtual:pwa-register'
import './styles/global.css'
import './mvp.css'

registerSW({ immediate: true })

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ToastProvider><MedicinesProvider><IntakesProvider><App /><ToastContainer /></IntakesProvider></MedicinesProvider></ToastProvider>
  </StrictMode>,
)
