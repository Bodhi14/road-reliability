import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/health': process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
      '/freshness': process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
      '/reliability': process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
      '/predict': process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000',
    },
  },
})
