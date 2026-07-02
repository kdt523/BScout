import { BrowserRouter, Routes, Route, Link } from 'react-router-dom';
import Dashboard from './screens/Dashboard';
import Room from './screens/Room';
import Report from './screens/Report';

function Layout({ children }) {
  return (
    <div className="app-layout">
      <header className="app-header">
        <Link to="/" className="logo-link group">
          <div className="logo-icon group-hover">
            <span>B</span>
          </div>
          <span className="logo-text">
            B <span>Scout</span>
          </span>
        </Link>
        
        <div className="header-nav">
          <a href="https://github.com" target="_blank" rel="noreferrer" className="nav-link">GitHub</a>
          <div className="nav-divider" />
          <div className="online-status">
            <div className="status-indicator" />
            <span>Agents Online</span>
          </div>
        </div>
      </header>

      <main className="app-main">
        {children}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/room/:roomId" element={<Room />} />
          <Route path="/report/:sessionId" element={<Report />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
