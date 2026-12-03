import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const { NETPULSE_API_TARGET } = loadEnv(mode, process.cwd(), 'NETPULSE_')
  const proxy = {
    '^/api/': {
      target: NETPULSE_API_TARGET || 'http://127.0.0.1:8001',
      rewrite: (path: string) => path.replace(/^\/api/, ''),
    },
  }

  return {
    plugins: [react()],
    server: { proxy },
    preview: { proxy },
  }
})
