import { apiJson, apiFetch, getToken } from './client.js';

export const listConversations = () => apiJson('/conversations');

export const createConversation = (title = null) =>
  apiJson('/conversations', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });

export const deleteConversation = (id) =>
  apiFetch(`/conversations/${id}`, { method: 'DELETE' });

/**
 * Stream a chat message via SSE.
 *
 * onEvent is called with { type, data } for each SSE frame:
 *   type: 'agent_started' | 'token' | 'clarification' | 'done' | 'error'
 *
 * Returns an AbortController — call .abort() to cancel.
 */
export function streamChat(message, conversationId, onEvent) {
  const controller = new AbortController();
  const token = getToken();

  (async () => {
    try {
      const res = await fetch('/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          message,
          conversation_id: conversationId || null,
        }),
        signal: controller.signal,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Stream failed' }));
        onEvent({ type: 'error', data: { message: err.detail } });
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        // SSE frames are separated by \n\n
        const parts = buffer.split('\n\n');
        buffer = parts.pop(); // keep incomplete tail

        for (const part of parts) {
          if (!part.trim()) continue;
          let eventType = 'message';
          let dataStr = '';
          for (const line of part.split('\n')) {
            if (line.startsWith('event: ')) eventType = line.slice(7).trim();
            else if (line.startsWith('data: ')) dataStr = line.slice(6).trim();
          }
          if (!dataStr) continue;
          try {
            onEvent({ type: eventType, data: JSON.parse(dataStr) });
          } catch {
            onEvent({ type: eventType, data: dataStr });
          }
        }
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        onEvent({ type: 'error', data: { message: err.message } });
      }
    }
  })();

  return controller;
}
