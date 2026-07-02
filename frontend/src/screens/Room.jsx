import { useEffect, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ChevronLeft, Map as MapIcon, MessageSquare, FileText, Send, Download, Target } from 'lucide-react';
import { useRoomStore } from '../stores';
import { AGENT_COLORS, AGENT_ICONS, getScoreLevel } from '../core/constants';
import MapComponent from '../components/Map';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

export default function Room() {
  const { roomId } = useParams();
  const navigate = useNavigate();
  const bottomRef = useRef(null);
  
  const [chatInput, setChatInput] = useState('');
  const [view, setView] = useState('split'); // split, map, chat

  const {
    connect, disconnect, reset, messages, isComplete, statusMessage,
    currentAgent, agentStates, reportData, zones, sendMessage,
  } = useRoomStore();

  useEffect(() => {
    reset();           // clear any stale state from previous rooms
    connect(roomId, roomId);
    return () => disconnect();
  }, [roomId]);   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, statusMessage]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    const msg = chatInput;
    setChatInput('');
    await sendMessage(msg);
  };

  const AgentStatus = () => (
    <div className="agent-status-scroll">
      {Object.entries(agentStates).map(([agent, state]) => {
        if (agent === 'Consensus') return null;
        const color = AGENT_COLORS[agent];
        const icon = AGENT_ICONS[agent];
        const isActive = state === 'active';
        const isDone = state === 'done';
        
        return (
          <div 
            key={agent} 
            className={`agent-status-item ${isActive ? 'active' : isDone ? 'done' : 'waiting'}`}
          >
            <div className="agent-icon-wrapper">
              {icon}
              {isActive && <span className="agent-ping" />}
            </div>
            <span className="agent-name" style={{ color: isActive ? color : isDone ? '#10B981' : '#94A3B8' }}>
              {agent}
            </span>
            <span className="agent-state">{state}</span>
          </div>
        );
      })}
    </div>
  );

  const MessageBubble = ({ msg }) => {
    const isUser = msg.role === 'user';
    const isSystem = msg.role === 'system';
    
    if (isSystem) {
      if (msg.type === 'orchestration') {
        return (
          <div className="message-system">
            <span className="message-system-badge">{msg.content}</span>
          </div>
        );
      }
      if (msg.type === 'status') {
        return (
          <div className="message-status">
            <span className="message-status-text">{msg.content}</span>
          </div>
        );
      }
      if (msg.type === 'error') {
        return (
          <div className="message-system">
            <span className="message-system-badge" style={{ backgroundColor: '#EF4444', color: 'white' }}>
              ERROR: {msg.content}
            </span>
          </div>
        );
      }
      return null;
    }

    const agentColor = AGENT_COLORS[msg.sender] || '#94A3B8';
    const agentIcon = AGENT_ICONS[msg.sender] || '🤖';

    return (
      <div className={`message-wrapper ${isUser ? 'is-user' : 'is-agent'}`}>
        {!isUser && (
          <div className="message-agent-header">
            <span className="message-agent-icon">{agentIcon}</span>
            <span className="message-agent-name" style={{ color: agentColor }}>
              {msg.sender.toUpperCase()}
            </span>
          </div>
        )}
        <div className={`message-bubble ${isUser ? 'bubble-user' : 'bubble-agent'}`}>
          <div className="markdown-content">
            <Markdown remarkPlugins={[remarkGfm]}>{msg.content}</Markdown>
          </div>
          
          {msg.data?.diagnostics && (
            <div className="message-diagnostics">
              {msg.data.diagnostics.provider && <span>{msg.data.diagnostics.provider} • {msg.data.diagnostics.model}</span>}
              {msg.data.diagnostics.latency_sec && <span>{msg.data.diagnostics.latency_sec}s</span>}
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="room-layout">
      {/* Header */}
      <div className="room-header">
        <div className="room-header-left">
          <button onClick={() => navigate('/')} className="btn-back-icon">
            <ChevronLeft size={20} />
          </button>
          <div className="header-divider" />
          <div className="room-status-indicator">
            <div className={`status-dot ${isComplete ? 'complete' : 'running'}`} />
            <span className="status-text">
              {isComplete ? 'Analysis Complete' : statusMessage || 'Initializing...'}
            </span>
          </div>
        </div>

        {isComplete && reportData && (
          <button 
            onClick={() => navigate(`/report/${roomId}`)}
            className="btn btn-primary btn-sm btn-report"
          >
            <FileText size={14} /> View Report
          </button>
        )}

        {/* View toggles (mobile) */}
        <div className="view-toggles-mobile">
          <button onClick={() => setView('chat')} className={`toggle-btn ${view === 'chat' ? 'active' : ''}`}>
            <MessageSquare size={16} />
          </button>
          <button onClick={() => setView('map')} className={`toggle-btn ${view === 'map' ? 'active' : ''}`}>
            <MapIcon size={16} />
          </button>
        </div>
      </div>

      {/* Main Layout */}
      <div className="room-main">
        {/* Left: Chat/Logs */}
        <div className={`room-chat-col ${view === 'map' ? 'hidden-mobile' : ''}`}>
          <div className="room-chat-scroll">
            <AgentStatus />
            
            <div className="message-list">
              {messages.map(m => <MessageBubble key={m.id} msg={m} />)}
              <div ref={bottomRef} />
            </div>
            
            {!isComplete && (
              <div className="typing-indicator">
                <div className="loader loader-small" />
                {currentAgent} is typing...
              </div>
            )}
          </div>

          <div className="room-chat-input-area">
            <form onSubmit={handleSend} className="chat-form">
              <input
                type="text"
                value={chatInput}
                onChange={e => setChatInput(e.target.value)}
                placeholder={isComplete ? "Ask a follow-up question..." : "Agent network running..."}
                className="input chat-input"
                disabled={!isComplete && currentAgent !== 'Business Planner'}
              />
              <button 
                type="submit"
                disabled={!chatInput.trim() || (!isComplete && currentAgent !== 'Business Planner')}
                className="chat-send-btn"
              >
                <Send size={18} />
              </button>
            </form>
            <div className="chat-hint">
              Mention agents using @Location Scout, @Competitor Analyst, or @Business Planner
            </div>
          </div>
        </div>

        {/* Right: Map & Context */}
        <div className={`room-map-col ${view === 'chat' ? 'hidden-mobile' : ''}`}>
          <div className="room-map-wrapper">
            <MapComponent zones={zones} />
          </div>

          {/* Floating Context Panel (if complete) */}
          {isComplete && reportData && (
            <div className="room-floating-panel">
              
              <div className="card-glass panel-score-card animate-fade-in">
                <div className="panel-label">Opportunity Score</div>
                <div className="panel-score-wrap">
                  <span className="panel-score-value" style={{ color: getScoreLevel(reportData.opportunity_score).color }}>
                    {reportData.opportunity_score.toFixed(1)}
                  </span>
                  <span className="panel-score-max">/ 10</span>
                </div>
                <div className="panel-score-desc" style={{ color: getScoreLevel(reportData.opportunity_score).color }}>
                  {getScoreLevel(reportData.opportunity_score).label} Opportunity
                </div>
                
                <div className="panel-label" style={{ marginTop: '16px' }}>Top Recommendation</div>
                <div className="panel-rec-box">
                  <Target size={16} className="text-pink panel-rec-icon" />
                  <span className="panel-rec-text">{reportData.recommended_zone || zones[0]?.name || 'TBD'}</span>
                </div>
              </div>

              <div className="card-glass panel-actions-card animate-fade-in" style={{ animationDelay: '100ms' }}>
                <button onClick={() => navigate(`/report/${roomId}`)} className="btn btn-primary btn-full">
                  <FileText size={16} /> View Full Report
                </button>
                {reportData.pdf_url && (
                  <a href={reportData.pdf_url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-full">
                    <Download size={16} /> Download PDF
                  </a>
                )}
              </div>
              
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
