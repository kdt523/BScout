// B Scout Frontend Constants

export const API_BASE = import.meta.env.VITE_API_URL || '';

export const MAPBOX_TOKEN = 'your_mapbox_token_here';

export const AGENT_COLORS = {
  'Orchestrator': '#FF187F',
  'Location Scout': '#3B82F6',
  'Competitor Analyst': '#8B5CF6',
  'Business Planner': '#10B981',
  'system': '#64748B',
};

export const AGENT_ICONS = {
  'Orchestrator': '⚡',
  'Location Scout': '🗺️',
  'Competitor Analyst': '📊',
  'Business Planner': '📋',
  'system': '🔧',
};

export const SCORE_LEVELS = [
  { min: 8.5, label: 'Exceptional', color: '#10B981' },
  { min: 7.0, label: 'Strong', color: '#22D3EE' },
  { min: 5.5, label: 'Moderate', color: '#F59E0B' },
  { min: 4.0, label: 'Below Average', color: '#F97316' },
  { min: 0,   label: 'Challenging', color: '#EF4444' },
];

export function getScoreLevel(score) {
  return SCORE_LEVELS.find(l => score >= l.min) || SCORE_LEVELS[SCORE_LEVELS.length - 1];
}

export const QUICK_BUSINESSES = [
  'Specialty Coffee Shop',
  'Boutique Retail',
  'Co-working Space',
  'Restaurant',
  'Gym & Fitness Studio',
  'Pharmacy',
];

export const QUICK_CITIES = [
  'Naga City, Philippines',
  'Manila, Philippines',
  'New York, United States',
  'Tokyo, Japan',
  'Paris, France',
  'Dubai, UAE',
  'Singapore',
  'Bangkok, Thailand',
];

export const ORCHESTRATION_STAGES = {
  room_open: { agent: 'Orchestrator', state: 'active' },
  shared_context_ready: { agent: 'Orchestrator', state: 'done' },
  parallel_handoff: { agent: 'parallel', state: 'active' },
  location_scrape: { agent: 'Location Scout', state: 'active' },
  location_package_ready: { agent: 'Location Scout', state: 'done' },
  competitor_scrape: { agent: 'Competitor Analyst', state: 'active' },
  competitor_package_ready: { agent: 'Competitor Analyst', state: 'done' },
  merge_handoff: { agent: 'merge', state: 'active' },
  strategy_research: { agent: 'Business Planner', state: 'active' },
  registration_research: { agent: 'Business Planner', state: 'active' },
  planner_synthesis_ready: { agent: 'Business Planner', state: 'done' },
  consensus_closed: { agent: 'Consensus', state: 'done' },
};
