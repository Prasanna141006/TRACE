import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import { fileURLToPath } from 'node:url'

const envDir = fileURLToPath(new URL('../', import.meta.url))

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, envDir, 'TRACE_')
  const target = env.TRACE_VITE_PROXY_TARGET || 'http://127.0.0.1:8000'
  const proxy = { '^/(api|health|ready)(/|\\?|$)': { target } }

  return {
    envDir,
    cacheDir: process.env.TRACE_E2E_VITE === '1' ? 'node_modules/.vite-e2e' : 'node_modules/.vite',
    plugins: [react(), tailwindcss()],
    optimizeDeps: { include: ['firebase/app', 'firebase/auth', 'firebase/firestore/lite'] },
    server: { port: 5173, strictPort: true, proxy },
    preview: { proxy },
  }
})
