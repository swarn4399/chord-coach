import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // The API (`make serve`) runs on :8000; proxying keeps the page same-origin (ADR-0033).
  server: {
    proxy: {
      '/analyze': 'http://localhost:8000',
    },
  },
})
