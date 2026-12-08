import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  timeout: 60_000,
  expect: { timeout: 15_000 },
  use: {
    baseURL: 'http://127.0.0.1:5174',
    launchOptions: { executablePath: process.env.TRACE_TEST_BROWSER },
  },
  webServer: {
    command: `"${process.execPath}" node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5174 --bypass-lock`,
    url: 'http://127.0.0.1:5174',
    env: {
      TRACE_E2E_VITE: '1',
      TRACE_VITE_PROXY_TARGET: 'http://127.0.0.1:8000',
      VITE_API_ORIGIN: '',
      VITE_FIREBASE_API_KEY: 'demo-api-key',
      VITE_FIREBASE_AUTH_DOMAIN: 'localhost',
      VITE_FIREBASE_PROJECT_ID: 'demo-trace',
      VITE_FIREBASE_APP_ID: '1:123456789:web:trace',
      VITE_FIREBASE_AUTH_EMULATOR_URL: 'http://127.0.0.1:9099',
      VITE_FIRESTORE_EMULATOR_PORT: '',
    },
  },
})
