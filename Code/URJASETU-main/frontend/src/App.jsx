import React, { useState } from 'react';
import Dashboard from './pages/Dashboard';
import Feeders from './pages/Feeders';
import Optimization from './pages/Optimization';
import History from './pages/History';
import { Zap, LayoutGrid, Network, Calculator, ClipboardList } from 'lucide-react';

export default function App() {
  const [currentPage, setCurrentPage] = useState('DASHBOARD');

  return (
    <div className="app-container">
      {/* Substation Control Top Bar */}
      <header className="top-navbar">
        <div className="brand-section">
          <div className="brand-mark">
            <Zap size={17} />
          </div>
          <div>
            <div className="brand-title">UrjaSetu</div>
            <div className="brand-subtitle">VIDARBHA 33/11kV DISPATCH</div>
          </div>
        </div>

        <nav className="nav-links" aria-label="Primary Navigation">
          <button
            className={`nav-item ${currentPage === 'DASHBOARD' ? 'active' : ''}`}
            onClick={() => setCurrentPage('DASHBOARD')}
          >
            <LayoutGrid size={15} />
            <span>Dispatch Overview</span>
          </button>
          <button
            className={`nav-item ${currentPage === 'FEEDERS' ? 'active' : ''}`}
            onClick={() => setCurrentPage('FEEDERS')}
          >
            <Network size={15} />
            <span>Feeder Registry</span>
          </button>
          <button
            className={`nav-item ${currentPage === 'OPTIMIZATION' ? 'active' : ''}`}
            onClick={() => setCurrentPage('OPTIMIZATION')}
          >
            <Calculator size={15} />
            <span>Solver Sandbox</span>
          </button>
          <button
            className={`nav-item ${currentPage === 'HISTORY' ? 'active' : ''}`}
            onClick={() => setCurrentPage('HISTORY')}
          >
            <ClipboardList size={15} />
            <span>Audit & Outages</span>
          </button>
        </nav>

        <div className="header-status-badge">
          <span className="status-dot"></span>
          <span>HiGHS SOLVER READY</span>
        </div>
      </header>

      <main className="main-content">
        {currentPage === 'DASHBOARD' && <Dashboard />}
        {currentPage === 'FEEDERS' && <Feeders />}
        {currentPage === 'OPTIMIZATION' && <Optimization />}
        {currentPage === 'HISTORY' && <History />}
      </main>

      <footer style={{
        padding: '1rem 1.75rem',
        borderTop: '1px solid var(--border-subtle)',
        fontSize: '0.76rem',
        color: 'var(--text-muted)',
        display: 'flex',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '0.5rem',
        background: '#0D1117',
      }}>
        <span>UrjaSetu Rural Load Shedding Decision Support System</span>
        <span className="mono">Engine: SciPy HiGHS • 15 Villages / 20 Feeders</span>
      </footer>
    </div>
  );
}
