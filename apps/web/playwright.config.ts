import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './e2e',
  timeout: 30000,
  use: { baseURL: process.env.E2E_BASE_URL || 'http://localhost:5173', trace: 'on-first-retry' },
  webServer: process.env.E2E_BASE_URL ? undefined : { command: 'bun run dev', port: 5173, reuseExistingServer: true },
})
