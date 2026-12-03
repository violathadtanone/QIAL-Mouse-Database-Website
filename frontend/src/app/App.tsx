import { Route, Routes, Link, Navigate } from 'react-router-dom'
import { SiteLayout } from '../components/SiteLayout'
import { Home } from '../pages/Home'
import { Database } from '../pages/Database'
import { AnimalDetails } from '../pages/AnimalDetails'
import { ScanDetails } from '../pages/ScanDetails'
import { Imaging } from '../pages/Imaging'
import { DataAnalysis } from '../pages/DataAnalysis'

export function App() {
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route index element={<Home />} />
        <Route path="database" element={<Database />} />
        <Route path="analysis" element={<DataAnalysis />} />
        <Route path="animals/:animalId" element={<AnimalDetails />} />
        <Route path="imaging" element={<Imaging />} />
        <Route path="imaging/:imageId" element={<ScanDetails />} />
        <Route path="explore" element={<Navigate to="/database" replace />} />
        <Route path="studies" element={<Navigate to="/database" replace />} />
        <Route path="about" element={<Navigate to="/" replace />} />
        <Route path="assistant" element={<Navigate to="/" replace />} />
        <Route
          path="*"
          element={
            <section className="section container empty-state">
              <span className="eyebrow">404</span>
              <h1>Page not found</h1>
              <p>The page could not be found.</p>
              <Link className="button button-primary" to="/">
                Return home
              </Link>
            </section>
          }
        />
      </Route>
    </Routes>
  )
}
