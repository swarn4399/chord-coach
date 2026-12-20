import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // The API (`make serve`) runs on :8000; proxying keeps the page same-origin (ADR-0033).
  // `/record` is the mic WebSocket (ADR-0041); the page polls `/health` (ADR-0044);
  // `/songs` is the song library (ADR-0052).
  server: {
    proxy: {
      '/analyze': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
      '/record': { target: 'ws://localhost:8000', ws: true },
      '/songs': 'http://localhost:8000',
    },
  },
})
