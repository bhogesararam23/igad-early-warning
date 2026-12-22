import { NavLink, Route, Routes } from 'react-router-dom';
import OverviewPage from './pages/OverviewPage';
import LocationPage from './pages/LocationPage';
import AlertsPage from './pages/AlertsPage';
import MethodologyPage from './pages/MethodologyPage';

const linkClass = ({ isActive }) =>
  `px-3 py-2 rounded-lg text-sm ${isActive ? 'bg-sand-900 text-sand-50' : 'text-sand-900 hover:bg-sand-200'}`;

export default function App() {
  return (
    <div className="min-h-screen">
      <header className="border-b border-sand-200 bg-white/70 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 py-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-clay-700">Open climate archive</p>
            <h1 className="text-2xl font-semibold text-sand-900">IGAD Early Warning</h1>
          </div>
          <nav className="flex gap-2">
            <NavLink to="/" className={linkClass} end>Overview</NavLink>
            <NavLink to="/alerts" className={linkClass}>Alerts</NavLink>
            <NavLink to="/methodology" className={linkClass}>Methodology</NavLink>
          </nav>
        </div>
      </header>
      <main className="max-w-7xl mx-auto px-4 py-6">
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/locations/:locationId" element={<LocationPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/methodology" element={<MethodologyPage />} />
        </Routes>
      </main>
    </div>
  );
}
