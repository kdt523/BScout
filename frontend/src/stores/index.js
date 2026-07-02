// B Scout — Zustand Stores

import { create } from 'zustand';
import * as api from '../services/apiService.js';
import { SSEService } from '../services/sseService.js';
import { ORCHESTRATION_STAGES } from '../core/constants.js';

// ============================================================
// Session Store
// ============================================================
export const useSessionStore = create((set, get) => ({
  sessions: JSON.parse(localStorage.getItem('bscout_sessions') || '[]'),

  addSession(session) {
    const sessions = [session, ...get().sessions.slice(0, 19)];
    localStorage.setItem('bscout_sessions', JSON.stringify(sessions));
    set({ sessions });
  },

  async createSession(payload) {
    const data = await api.createRoom(payload);
    const session = {
      roomId: data.room_id,
      sessionId: data.session_id,
      businessType: payload.business_type,
      city: payload.city,
      createdAt: new Date().toISOString(),
    };
    get().addSession(session);
    return data;
  },
}));

// ============================================================
// Room Store
// ============================================================
export const useRoomStore = create((set, get) => ({
  roomId: null,
  sessionId: null,
  messages: [],
  isComplete: false,
  isStreaming: false,
  currentAgent: 'Orchestrator',
  statusMessage: 'Initializing…',
  agentStates: {
    'Orchestrator': 'waiting',
    'Location Scout': 'waiting',
    'Competitor Analyst': 'waiting',
    'Business Planner': 'waiting',
    'Consensus': 'waiting',
  },
  reportData: null,
  zones: [],
  events: [],
  mapCenter: null,
  _sseService: null,

  reset() {
    const svc = get()._sseService;
    if (svc) svc.close();
    set({
      roomId: null, sessionId: null, messages: [], isComplete: false,
      isStreaming: false, currentAgent: 'Orchestrator', statusMessage: 'Initializing…',
      agentStates: {
        'Orchestrator': 'waiting', 'Location Scout': 'waiting',
        'Competitor Analyst': 'waiting', 'Business Planner': 'waiting', 'Consensus': 'waiting',
      },
      reportData: null, zones: [], events: [], mapCenter: null, _sseService: null,
    });
  },

  connect(roomId, sessionId) {
    set({ roomId, sessionId, isStreaming: true });
    const streamUrl = api.getStreamUrl(roomId);
    const svc = new SSEService(
      streamUrl,
      (msg) => get()._handleMessage(msg),
      (err) => { console.error('SSE error:', err); set({ isStreaming: false }); },
    );
    svc.connect();
    set({ _sseService: svc });
  },

  disconnect() {
    const svc = get()._sseService;
    if (svc) svc.close();
    set({ isStreaming: false, _sseService: null });
  },

  _handleMessage(msg) {
    const { messages } = get();
    // Deduplicate by id
    if (messages.find(m => m.id === msg.id)) return;

    set(state => ({ messages: [...state.messages, msg] }));

    // Update agent states from orchestration events
    if (msg.type === 'orchestration') {
      const stage = msg.data?.stage;
      const stageInfo = ORCHESTRATION_STAGES[stage];
      if (stageInfo) {
        const { agentStates } = get();
        const newStates = { ...agentStates };

        if (stageInfo.agent === 'parallel') {
          newStates['Location Scout'] = 'active';
          newStates['Competitor Analyst'] = 'active';
        } else if (stageInfo.agent === 'merge') {
          newStates['Location Scout'] = newStates['Location Scout'] === 'active' ? 'done' : newStates['Location Scout'];
          newStates['Competitor Analyst'] = newStates['Competitor Analyst'] === 'active' ? 'done' : newStates['Competitor Analyst'];
        } else if (stageInfo.agent && stageInfo.agent !== 'Consensus') {
          newStates[stageInfo.agent] = stageInfo.state;
        } else if (stageInfo.agent === 'Consensus') {
          newStates['Consensus'] = 'done';
        }

        const activeAgent = Object.entries(newStates).find(([, s]) => s === 'active')?.[0] || 'Orchestrator';
        set({ agentStates: newStates, currentAgent: activeAgent });
      }
      set({ statusMessage: msg.content || '' });

      // Only mark complete on the final consensus_closed stage
      if (stage === 'consensus_closed') {
        set({ isComplete: true });
        get().disconnect();
      }
    }

    if (msg.type === 'status') {
      set({ statusMessage: msg.content || '' });
    }

    // Extract report data from business planner package
    if (msg.type === 'data' && msg.data?.type === 'planner_package') {
      const d = msg.data;
      const zones = d.zones || [];
      const center = zones[0] ? { lat: zones[0].lat, lng: zones[0].lng } : null;
      // Merge plan_details fields to the top level for easy access in UI
      const reportData = {
        ...d,
        ...(d.plan_details || {}),
        opportunity_score: d.opportunity_score ?? d.plan_details?.opportunity_score,
        recommended_zone: d.recommended_zone || d.plan_details?.recommended_zone,
      };
      set({
        reportData,
        zones,
        events: d.events || [],
        mapCenter: center,
      });
    }

    // Extract zones from location package
    if (msg.type === 'data' && msg.data?.type === 'location_package') {
      const zones = msg.data.zones || [];
      if (zones.length > 0) {
        const center = { lat: zones[0].lat, lng: zones[0].lng };
        set({ zones, mapCenter: center });
      }
    }
  },

  async sendMessage(content) {
    const { roomId } = get();
    if (!roomId) return false;
    try {
      await api.sendMessage(roomId, content);
      return true;
    } catch {
      return false;
    }
  },
}));

// ============================================================
// Report Store
// ============================================================
export const useReportStore = create((set) => ({
  reports: [],
  currentReport: null,
  loading: false,
  error: null,

  async loadReports() {
    set({ loading: true, error: null });
    try {
      const data = await api.listReports();
      set({ reports: data.reports || [], loading: false });
    } catch (e) {
      set({ error: e.message, loading: false });
    }
  },

  async loadReport(sessionId) {
    set({ loading: true, error: null });
    try {
      const data = await api.getReport(sessionId);
      set({ currentReport: data, loading: false });
    } catch (e) {
      set({ error: e.message, loading: false });
    }
  },
}));
