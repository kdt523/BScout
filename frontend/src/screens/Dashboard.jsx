import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, Compass, MapPin, Zap } from 'lucide-react';
import { useSessionStore } from '../stores';
import { QUICK_BUSINESSES, QUICK_CITIES } from '../core/constants';

export default function Dashboard() {
  const navigate = useNavigate();
  const createSession = useSessionStore(s => s.createSession);
  const recentSessions = useSessionStore(s => s.sessions).slice(0, 5);

  const [businessType, setBusinessType] = useState('');
  const [city, setCity] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleStart = async (e) => {
    e.preventDefault();
    if (!businessType.trim() || !city.trim()) return;

    setLoading(true);
    setError(null);
    try {
      const data = await createSession({
        business_type: businessType,
        city: city,
        user_locale: navigator.language,
      });
      navigate(`/room/${data.room_id}`);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  return (
    <div className="dashboard-container">
      <div className="dashboard-header animate-fade-in">
        <div className="badge badge-pink" style={{ marginBottom: '16px' }}>
          <Zap size={16} />
          <span>AI-Powered Market Intelligence</span>
        </div>
        <h1 className="dashboard-title">
          Find your next <br />
          <span className="text-gradient-pink">winning location.</span>
        </h1>
        <p className="dashboard-subtitle">
          Deploy a team of 4 specialized AI agents to analyze foot traffic, 
          competitors, and demographics in seconds.
        </p>
      </div>

      <div className="card card-glass dashboard-form-wrapper animate-slide-up" style={{ animationDelay: '100ms' }}>
        <form onSubmit={handleStart} className="dashboard-form">
          <div className="input-group">
            <Compass className="input-icon" size={20} />
            <input
              type="text"
              className="input-field"
              placeholder="Business Type (e.g. Coffee Shop)"
              value={businessType}
              onChange={e => setBusinessType(e.target.value)}
              disabled={loading}
              required
            />
          </div>
          <div className="form-divider" />
          <div className="input-group">
            <MapPin className="input-icon" size={20} />
            <input
              type="text"
              className="input-field"
              placeholder="City (e.g. Paris, France)"
              value={city}
              onChange={e => setCity(e.target.value)}
              disabled={loading}
              required
            />
          </div>
          <button
            type="submit"
            disabled={loading || !businessType.trim() || !city.trim()}
            className="btn btn-primary btn-submit"
          >
            {loading ? <div className="loader" /> : 'Scout Now'}
          </button>
        </form>
      </div>

      {error && (
        <div className="error-message animate-fade-in">
          {error}
        </div>
      )}

      <div className="dashboard-grid animate-slide-up" style={{ animationDelay: '200ms' }}>
        {/* Quick Starts */}
        <div className="dashboard-section">
          <h3 className="section-title">Trending Concepts</h3>
          <div className="chip-group">
            {QUICK_BUSINESSES.map(b => (
              <button
                key={b}
                type="button"
                className={`chip ${businessType === b ? 'active' : ''}`}
                onClick={() => setBusinessType(b)}
              >
                {b}
              </button>
            ))}
          </div>
          <div className="chip-group" style={{ marginTop: '16px' }}>
            {QUICK_CITIES.map(c => (
              <button
                key={c}
                type="button"
                className={`chip ${city === c ? 'active' : ''}`}
                onClick={() => setCity(c)}
              >
                <MapPin size={12} className="chip-icon" /> {c.split(',')[0]}
              </button>
            ))}
          </div>
        </div>

        {/* Recent Activity */}
        <div className="dashboard-section">
          <h3 className="section-title">Recent Intelligence</h3>
          {recentSessions.length === 0 ? (
            <div className="card text-center text-muted" style={{ padding: '24px' }}>
              No recent scouts. Start your first mission above.
            </div>
          ) : (
            <div className="recent-list">
              {recentSessions.map(session => (
                <div
                  key={session.roomId}
                  onClick={() => navigate(`/room/${session.roomId}`)}
                  className="card card-hover recent-item"
                >
                  <div>
                    <h4 className="recent-title">{session.businessType}</h4>
                    <p className="recent-subtitle">{session.city}</p>
                  </div>
                  <Search size={18} className="text-secondary" />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
