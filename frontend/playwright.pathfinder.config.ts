import { defineConfig, devices } from '@playwright/test'
export default defineConfig({ testDir: './tests/pathfinder', workers: 1, fullyParallel: false, timeout: 65000,
  expect: { timeout: 15000 }, reporter: [['list']], outputDir: './test-results/pathfinder',
  use: { baseURL: 'http://127.0.0.1:5174', ...devices['Desktop Chrome'], trace: 'retain-on-failure', screenshot: 'only-on-failure' } })
