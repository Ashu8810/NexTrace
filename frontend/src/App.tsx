import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { lazy, Suspense } from 'react'
import { LoadingState } from './components/Feedback'
import { AppShell } from './components/AppShell'
import { AccountsPage } from './pages/AccountsPage'
import { OverviewPage } from './pages/OverviewPage'
import { NotFoundPage } from './pages/PlaceholderPage'
const CompanyPage = lazy(() =>
  import('./pages/CompanyPage').then((module) => ({
    default: module.CompanyPage,
  })),
)
const TerritoryPage = lazy(() => import('./pages/TerritoryPage'))
const TrajectoryEntryPage = lazy(() => import('./pages/TrajectoryEntryPage'))
const LeadDiscoveryPage = lazy(() => import('./pages/LeadDiscoveryPage'))
const NextNeedPage = lazy(() => import('./pages/NextNeedPage'))
const PathfinderPage = lazy(() => import('./pages/PathfinderPage'))
const CollectionPage = lazy(() => import('./pages/CollectionPage'))

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<OverviewPage />} />
          <Route path="collect" element={<Suspense fallback={<LoadingState message="Opening public sources…" />}><CollectionPage /></Suspense>} />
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
            element={<Suspense fallback={<LoadingState message="Opening Next-Need Intelligence…"/>}><NextNeedPage/></Suspense>}
          />
          <Route
            path="pathfinder"
            element={<Suspense fallback={<LoadingState message="Opening Opportunity Pathfinder…"/>}><PathfinderPage/></Suspense>}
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
