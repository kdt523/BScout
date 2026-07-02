// B Scout — API Service
import { API_BASE } from '../core/constants.js';

const headers = () => ({
  'Content-Type': 'application/json',
  'Accept': 'application/json',
});

async function request(method, path, body) {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: headers(),
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${method} ${path} → ${res.status}: ${text.slice(0, 200)}`);
  }
  return res.json();
}

// ---- Rooms ----
export const createRoom = (payload) => request('POST', '/api/rooms/create', payload);
export const getMessages = (roomId) => request('GET', `/api/rooms/${roomId}/messages`);
export const sendMessage = (roomId, content) => request('POST', `/api/rooms/${roomId}/messages`, { content });

// ---- Reports ----
export const listReports = () => request('GET', '/api/reports');
export const getReport = (sessionId) => request('GET', `/api/reports/${sessionId}`);

// ---- Config ----
export const getMapboxConfig = () => request('GET', '/api/config/mapbox');
export const getProviderConfig = () => request('GET', '/api/config/providers');

// ---- Health ----
export const getHealth = () => request('GET', '/api/health');

// ---- SSE Stream URL ----
export const getStreamUrl = (roomId) => `${API_BASE}/api/rooms/${roomId}/stream`;

// ---- PDF URL ----
export const getPdfUrl = (sessionId) => `${API_BASE}/static/reports/${sessionId}_business_plan.pdf`;
