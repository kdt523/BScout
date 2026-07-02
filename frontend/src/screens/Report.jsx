import { useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ChevronLeft, Download, MapPin, Target, Users, Activity, Zap, Building } from 'lucide-react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useReportStore } from '../stores';
import { getScoreLevel } from '../core/constants';
import MapComponent from '../components/Map';

export default function Report() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const { currentReport: report, loadReport, loading, error } = useReportStore();

  useEffect(() => {
    if (sessionId) loadReport(sessionId);
  }, [sessionId, loadReport]);

  if (loading) {
    return (
      <div className="report-loading">
        <div className="loader loader-large" />
        <p className="text-muted">Loading intelligence report...</p>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="report-error">
        Failed to load report: {error || 'Not found'}
      </div>
    );
  }

  const { plan_details: pd = {}, zones = [], land_research = [], events = [], demographics = {} } = report;
  const scoreLvl = getScoreLevel(report.opportunity_score || 0);

  return (
    <div className="report-container">
      
      {/* Header Actions */}
      <div className="report-header-actions">
        <button onClick={() => navigate(-1)} className="btn btn-ghost btn-back">
          <ChevronLeft size={16} /> Back to Session
        </button>
        <div className="header-actions-right">
          {report.pdf_url && (
            <a href={report.pdf_url} target="_blank" rel="noreferrer" className="btn btn-primary btn-download">
              <Download size={16} /> Download PDF
            </a>
          )}
        </div>
      </div>

      {/* Title block */}
      <div className="report-title-block">
        <div className="badge badge-pink report-badge">
          Final Intelligence Report
        </div>
        <h1 className="report-title">
          {report.business_type}
        </h1>
        <p className="report-subtitle">
          <MapPin size={20} /> {report.city}, {report.market_profile?.country_name}
        </p>
      </div>

      {/* Top Stats Grid */}
      <div className="stats-grid">
        
        {/* Score Card */}
        <div className="card card-glass stat-card stat-card-main" style={{ borderTopColor: scoreLvl.color }}>
          <div className="stat-card-bg-score" style={{ color: scoreLvl.color }}>
            {report.opportunity_score?.toFixed(0)}
          </div>
          <div className="stat-card-title">Opportunity Score</div>
          <div className="stat-card-value-wrap">
            <span className="stat-card-value" style={{ color: scoreLvl.color }}>{report.opportunity_score?.toFixed(1)}</span>
            <span className="stat-card-max">/ 10</span>
          </div>
          <div className="stat-card-label" style={{ color: scoreLvl.color }}>{scoreLvl.label} Viability</div>
        </div>

        <div className="card stat-card">
          <div className="stat-card-title">
            <Target size={14} /> Recommended Zone
          </div>
          <div className="stat-card-value-text">
            {report.recommended_zone || zones[0]?.name || 'TBD'}
          </div>
          <div className="stat-card-desc">
            Ranked #1 of {zones.length} analyzed zones
          </div>
        </div>

        <div className="card stat-card">
          <div className="stat-card-title">
            <Users size={14} /> Market Demographics
          </div>
          <div className="stat-card-value-number">
            {demographics.population ? demographics.population.toLocaleString() : 'N/A'}
          </div>
          <div className="stat-card-desc">
            Est. Population • Confidence: <span className="capitalize text-primary">{demographics.population_confidence}</span>
          </div>
        </div>

        <div className="card stat-card">
          <div className="stat-card-title">
            <Activity size={14} /> Competitive Saturation
          </div>
          <div className="stat-card-value-number">
            {zones.reduce((sum, z) => sum + (z.competitor_count || 0), 0)}
          </div>
          <div className="stat-card-desc">
            Direct competitors mapped across zones
          </div>
        </div>

      </div>

      <div className="report-content-grid">
        
        {/* Left Column: Plan & Details */}
        <div className="report-main-col">
          
          <div className="card report-section-card">
            <h2 className="report-section-title text-pink">
              <Zap size={20} /> Executive Summary & Business Plan
            </h2>
            <div className="markdown-content">
              <Markdown remarkPlugins={[remarkGfm]}>{pd.full_plan || '*Business plan data unavailable*'}</Markdown>
            </div>
          </div>

          <div className="card report-section-card">
            <h2 className="report-section-title text-gold">
              <Building size={20} /> Registration & Compliance
            </h2>
            <div className="markdown-content">
              <Markdown remarkPlugins={[remarkGfm]}>{pd.registration_guide || '*Compliance guide unavailable*'}</Markdown>
            </div>
          </div>

        </div>

        {/* Right Column: Data Tables & Map */}
        <div className="report-side-col">
          
          <div className="report-map-wrap">
            <MapComponent zones={zones} />
          </div>

          {/* Zones Table */}
          <div className="card data-table-card">
            <div className="data-table-header">
              <h3>Analyzed Zones</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Zone</th>
                    <th>Traffic</th>
                    <th>Comp</th>
                    <th>Opp</th>
                  </tr>
                </thead>
                <tbody>
                  {zones.slice(0, 5).map(z => (
                    <tr key={z.name}>
                      <td className="zone-name-cell" title={z.name}>{z.name}</td>
                      <td>{z.traffic_score?.toFixed(1)}</td>
                      <td>{z.competitor_count}</td>
                      <td className="text-pink font-bold">{z.opportunity_score?.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Real Estate Table */}
          {land_research.length > 0 && (
            <div className="card data-table-card">
              <div className="data-table-header">
                <h3>Site Acquisition Estimates</h3>
              </div>
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Zone</th>
                      <th>Action</th>
                      <th>Est. Rent/Mo</th>
                    </tr>
                  </thead>
                  <tbody>
                    {land_research.slice(0, 3).map(lr => (
                      <tr key={lr.zone_name}>
                        <td className="zone-name-cell-small" title={lr.zone_name}>{lr.zone_name}</td>
                        <td>
                          <span className={`badge ${lr.decision.includes('BUY') ? 'badge-pink' : 'badge-gold'} badge-small`}>
                            {lr.decision.split(' ')[0]}
                          </span>
                        </td>
                        <td className="font-mono text-xs">{lr.currency_symbol}{lr.monthly_rent_total?.toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Events Table */}
          {events.length > 0 && (
            <div className="card data-table-card">
              <div className="data-table-header">
                <h3>Local Events & Seasonality</h3>
              </div>
              <div className="event-list">
                {events.slice(0, 4).map(e => (
                  <div key={e.name} className="event-item">
                    <div>
                      <div className="event-name" title={e.name}>{e.name}</div>
                      <div className="event-period">{e.period || 'Annual'}</div>
                    </div>
                    <span className={`badge ${e.impact === 'high' ? 'badge-pink' : e.impact === 'medium' ? 'badge-gold' : 'badge-muted'} badge-xs`}>
                      {e.impact}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
