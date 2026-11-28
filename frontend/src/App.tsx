import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { lazy, Suspense } from 'react'
import { LoadingState } from './components/Feedback'
import { AppShell } from './components/AppShell'
import { AccountsPage } from './pages/AccountsPage'
import { OverviewPage } from './pages/OverviewPage'
import { PlaceholderPage, NotFoundPage } from './pages/PlaceholderPage'
const CompanyPage = lazy(() =>
  import('./pages/CompanyPage').then((module) => ({
    default: module.CompanyPage,
  })),
)

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<OverviewPage />} />
          <Route path="accounts" element={<AccountsPage />} />
          <Route
            path="accounts/:companyId"
            element={
              <Suspense
                fallback={<LoadingState message="Opening account workspace…" />}
              >
                <CompanyPage />
              </Suspense>
            }
          />
          <Route
            path="territory"
            element={<PlaceholderPage module="territory" />}
          />
          <Route path="leads" element={<PlaceholderPage module="leads" />} />
          <Route
            path="next-need"
            element={<PlaceholderPage module="nextNeed" />}
          />
          <Route
            path="pathfinder"
            element={<PlaceholderPage module="pathfinder" />}
          />
          <Route
            path="trajectory"
            element={<PlaceholderPage module="trajectory" />}
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
