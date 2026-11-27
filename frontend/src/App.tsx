import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { AccountsPage } from './pages/AccountsPage'
import { CompanyPage } from './pages/CompanyPage'
import { OverviewPage } from './pages/OverviewPage'
import { PlaceholderPage, NotFoundPage } from './pages/PlaceholderPage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<OverviewPage />} />
          <Route path="accounts" element={<AccountsPage />} />
          <Route path="accounts/:companyId" element={<CompanyPage />} />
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
