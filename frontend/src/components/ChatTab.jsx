import { useEffect, useRef, useState } from 'react';
import {
  deleteConversation,
  listConversations,
  streamChat,
} from '../api/chat.js';

const FORMATS = ['standard', 'pioneer', 'modern', 'legacy', 'vintage', 'commander', 'pauper'];

export default function ChatTab() {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId]   = useState(null);
  const [messages, setMessages]           = useState([]);   // { role, content, agents, isClari }
  const [input, setInput]                 = useState('');
  const [streaming, setStreaming]         = useState(false);
  const [error, setError]                 = useState('');
  const abortRef    = useRef(null);
  const bottomRef   = useRef(null);
  const inputRef    = useRef(null);

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  async function loadConversations() {
    try {
      setConversations(await listConversations());
    } catch {
      // non-fatal
    }
  }

  function startNewChat() {
    abortRef.current?.abort();
    setActiveConvId(null);
    setMessages([]);
    setError('');
    inputRef.current?.focus();
  }

  function selectConversation(conv) {
    abortRef.current?.abort();
    setActiveConvId(conv.id);
    setMessages([]);
    setError('');
    inputRef.current?.focus();
  }

  async function handleDelete(e, id) {
    e.stopPropagation();
    await deleteConversation(id).catch(() => {});
    setConversations((prev) => prev.filter((c) => c.id !== id));
    if (activeConvId === id) startNewChat();
  }

  async function sendMessage(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text || streaming) return;

    setInput('');
    setError('');
    setStreaming(true);

    // Add user message and empty assistant placeholder
    setMessages((prev) => [
      ...prev,
      { role: 'user', content: text },
      { role: 'assistant', content: '', agents: [], isClari: false },
    ]);

    const ctrl = streamChat(text, activeConvId, ({ type, data }) => {
      switch (type) {
        case 'agent_started':
          setMessages((prev) => {
            const copy = [...prev];
            const last = { ...copy[copy.length - 1] };
            last.agents = [...(last.agents || []), data.agent];
            copy[copy.length - 1] = last;
            return copy;
          });
          break;

        case 'token':
          setMessages((prev) => {
            const copy = [...prev];
            const last = { ...copy[copy.length - 1] };
            last.content += data.content;
            copy[copy.length - 1] = last;
            return copy;
          });
          break;

        case 'clarification':
          setMessages((prev) => {
            const copy = [...prev];
            const last = { ...copy[copy.length - 1] };
            last.content   = data.question;
            last.isClari   = true;
            copy[copy.length - 1] = last;
            return copy;
          });
          if (data.conversation_id && !activeConvId) {
            setActiveConvId(data.conversation_id);
            loadConversations();
          }
          setStreaming(false);
          break;

        case 'done':
          if (data.conversation_id && !activeConvId) {
            setActiveConvId(data.conversation_id);
            loadConversations();
          }
          setStreaming(false);
          break;

        case 'error': {
          const msg = data.message || 'Stream error';
          // Show full traceback in the assistant bubble for easy reading in dev
          setMessages((prev) => {
            const copy = [...prev];
            const last = { ...copy[copy.length - 1] };
            last.content = msg;
            last.isError = true;
            copy[copy.length - 1] = last;
            return copy;
          });
          setStreaming(false);
          break;
        }
      }
    });

    abortRef.current = ctrl;
  }

  return (
    <div className="chat-layout">
      {/* ── Sidebar ── */}
      <aside className="chat-sidebar">
        <button className="btn-primary full-width" onClick={startNewChat}>
          + New chat
        </button>
        <ul className="conv-list">
          {conversations.map((c) => (
            <li
              key={c.id}
              className={`conv-item ${c.id === activeConvId ? 'active' : ''}`}
              onClick={() => selectConversation(c)}
            >
              <span className="conv-title">{c.title || 'Untitled'}</span>
              <button
                className="icon-btn"
                title="Delete"
                onClick={(e) => handleDelete(e, c.id)}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
        {activeConvId && (
          <p className="sidebar-note">History shows current session only.</p>
        )}
      </aside>

      {/* ── Messages ── */}
      <div className="chat-main">
        <div className="messages">
          {messages.length === 0 && (
            <p className="empty-hint">Ask anything — rules, card search, deck advice, meta…</p>
          )}
          {messages.map((msg, i) => (
            <div key={i} className={`message ${msg.role}`}>
              {msg.role === 'assistant' && msg.agents && msg.agents.length > 0 && (
                <div className="agent-badges">
                  {msg.agents.map((a) => (
                    <span key={a} className="agent-badge">{a}</span>
                  ))}
                </div>
              )}
              <div className={`bubble ${msg.isClari ? 'clarification' : ''} ${msg.isError ? 'error-trace' : ''}`}>
                {msg.content || (msg.role === 'assistant' && streaming ? (
                  <span className="typing">●●●</span>
                ) : null)}
              </div>
            </div>
          ))}
          {error && <p className="error stream-error">{error}</p>}
          <div ref={bottomRef} />
        </div>

        <form className="chat-input-row" onSubmit={sendMessage}>
          <input
            ref={inputRef}
            className="chat-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={streaming ? 'Waiting for response…' : 'Type a message…'}
            disabled={streaming}
          />
          <button type="submit" className="btn-primary" disabled={!input.trim() || streaming}>
            Send
          </button>
          {streaming && (
            <button
              type="button"
              className="btn-secondary"
              onClick={() => { abortRef.current?.abort(); setStreaming(false); }}
            >
              Stop
            </button>
          )}
        </form>
      </div>
    </div>
  );
}
