import { apiFetch, apiJson, getToken } from './client.js'

export const listJudgeConversations = () => apiJson('/judge/conversations')
export const getJudgeConversation = (id) => apiJson(`/judge/conversations/${id}`)
export const deleteJudgeConversation = (id) => apiFetch(`/conversations/${id}`, { method: 'DELETE' })

export const reportRuling = (messageId, note) =>
  apiJson('/judge/feedback', { method: 'POST', body: JSON.stringify({ message_id: messageId, note }) })

const ruleCache = new Map()

/** Text of one Comprehensive Rules entry, cached for the session. */
export function getRule(number) {
  if (!ruleCache.has(number)) {
    const p = apiJson(`/judge/rules/${encodeURIComponent(number)}`).catch((err) => {
      ruleCache.delete(number)
      throw err
    })
    ruleCache.set(number, p)
  }
  return ruleCache.get(number)
}

export function primeRule(rule) {
  if (rule?.rule && rule?.text && !ruleCache.has(rule.rule)) {
    ruleCache.set(rule.rule, Promise.resolve({ rule: rule.rule, text: rule.text, subrules: [] }))
  }
}

/**
 * Ask the judge. onEvent receives { type, data } for each server event:
 *   meta    { conversation_id }
 *   stage   { stage: 'reading' | 'gathering' | 'ruling' | 'double-checking', cards?, rules? }
 *   ruling  the structured ruling
 *   done    { conversation_id }
 *   error   { message }
 * Returns an AbortController.
 */
export function askJudge(message, conversationId, onEvent) {
  const controller = new AbortController()
  const token = getToken()

  ;(async () => {
    try {
      const res = await fetch('/judge/ask', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message, conversation_id: conversationId || null }),
        signal: controller.signal,
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        const message =
          res.status === 401
            ? 'Your session expired. Sign in again to keep asking.'
            : res.status === 429
              ? 'Too many questions in a short time. Wait a minute and try again.'
              : err.detail || `The server answered with ${res.status}.`
        onEvent({ type: 'error', data: { message } })
        return
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const frames = buffer.split('\n\n')
        buffer = frames.pop()
        for (const frame of frames) {
          let type = 'message'
          let data = ''
          for (const line of frame.split('\n')) {
            if (line.startsWith('event: ')) type = line.slice(7).trim()
            else if (line.startsWith('data: ')) data += line.slice(6)
          }
          if (!data) continue
          try {
            onEvent({ type, data: JSON.parse(data) })
          } catch {
            onEvent({ type, data })
          }
        }
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        onEvent({ type: 'error', data: { message: "Couldn't reach the server. Check that the backend is running." } })
      }
    }
  })()

  return controller
}
