import { defineConfig, devices } from '@playwright/test'
export default defineConfig({ testDir: './tests/next-needs', workers: 1, fullyParallel: false, timeout: 45000,
  expect: { timeout: 12000 }, reporter: [['list']], outputDir: './test-results/next-needs',
  use: { baseURL: 'http://127.0.0.1:5174', ...devices['Desktop Chrome'], trace: 'retain-on-failure', screenshot: 'only-on-failure' } })
