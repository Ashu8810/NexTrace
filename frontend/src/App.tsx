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
const TerritoryPage = lazy(() => import('./pages/TerritoryPage'))
const TrajectoryEntryPage = lazy(() => import('./pages/TrajectoryEntryPage'))
const LeadDiscoveryPage = lazy(() => import('./pages/LeadDiscoveryPage'))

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
            element={<Suspense fallback={<LoadingState message="Opening Territory Atlas…"/>}><TerritoryPage/></Suspense>}
          />
          <Route path="leads" element={<Suspense fallback={<LoadingState message="Opening Lead Discovery…"/>}><LeadDiscoveryPage/></Suspense>} />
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
            element={<Suspense fallback={<LoadingState message="Opening trajectory directory…"/>}><TrajectoryEntryPage/></Suspense>}
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
