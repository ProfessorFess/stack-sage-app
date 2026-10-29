import { useCallback, useEffect, useRef, useState } from 'react'
import { History, Plus, Trash2, X } from 'lucide-react'
import {
  askJudge,
  deleteJudgeConversation,
  getJudgeConversation,
  getRule,
  listJudgeConversations,
} from '@/api/judge'
import RulingCard from '@/components/judge/RulingCard'

const EXAMPLES = [
  'I attack with a 4/4 that has deathtouch and trample and it gets blocked by a 5/5. How much can I trample over?',
  'Blood Moon and Urborg, Tomb of Yawgmoth are both out. Are my lands Swamps?',
  'Can I respond to my opponent playing a land?',
  'In Commander, does my commander dying trigger its "when this dies" ability if I send it to the command zone?',
  'Does Rest in Peace stop Kitchen Finks from persisting?',
]

function stageText(stage) {
  if (!stage) return 'Reading the question'
  switch (stage.stage) {
    case 'gathering':
      return stage.cards?.length ? `Looking up ${listify(stage.cards)}` : 'Finding the rules that apply'
    case 'ruling':
      return stage.rules ? `Weighing ${stage.rules} rules` : 'Writing the ruling'
    case 'double-checking':
      return 'Taking a second look'
    default:
      return 'Reading the question'
  }
}

function listify(items) {
  if (items.length <= 2) return items.join(' and ')
  return `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`
}

export default function JudgePage() {
  const [conversations, setConversations] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [loadingThread, setLoadingThread] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [crDate, setCrDate] = useState('')
  const abortRef = useRef(null)
  const scrollRef = useRef(null)
  const inputRef = useRef(null)
  const activeIdRef = useRef(null)
  activeIdRef.current = activeId

  const refreshList = useCallback(() => {
    listJudgeConversations().then(setConversations).catch(() => {})
  }, [])

  useEffect(() => {
    refreshList()
    getRule('100.1')
      .then((r) => setCrDate(r.effective_date || ''))
      .catch(() => {})
    return () => abortRef.current?.abort()
  }, [refreshList])

  // Keep the newest turn in view by scrolling the thread pane itself (scrollIntoView
  // would also scroll the window on small screens).
  useEffect(() => {
    const el = scrollRef.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }, [messages])

  function newQuestion() {
    abortRef.current?.abort()
    setBusy(false)
    setActiveId(null)
    setMessages([])
    setHistoryOpen(false)
    requestAnimationFrame(() => inputRef.current?.focus())
  }

  async function openConversation(id) {
    if (id === activeId) {
      setHistoryOpen(false)
      return
    }
    abortRef.current?.abort()
    setBusy(false)
    setActiveId(id)
    setHistoryOpen(false)
    setLoadingThread(true)
    try {
      const convo = await getJudgeConversation(id)
      setMessages(
        convo.messages.map((m) =>
          m.role === 'user'
            ? { role: 'user', content: m.content }
            : m.ruling
              ? { role: 'assistant', status: 'done', ruling: m.ruling }
              : { role: 'assistant', status: 'error', error: m.content },
        ),
      )
    } catch {
      setMessages([{ role: 'assistant', status: 'error', error: "Couldn't load this conversation. Try opening it again." }])
    } finally {
      setLoadingThread(false)
    }
  }

  async function removeConversation(id) {
    await deleteJudgeConversation(id).catch(() => {})
    setConversations((prev) => prev.filter((c) => c.id !== id))
    if (id === activeId) newQuestion()
  }

  function ask(text) {
    const question = text.trim()
    if (!question || busy) return
    setInput('')
    setBusy(true)
    setMessages((prev) => [...prev, { role: 'user', content: question }, { role: 'assistant', status: 'pending' }])

    const updateLast = (patch) =>
      setMessages((prev) => {
        const copy = [...prev]
        copy[copy.length - 1] = { ...copy[copy.length - 1], ...patch }
        return copy
      })

    abortRef.current = askJudge(question, activeIdRef.current, ({ type, data }) => {
      if (type === 'meta' && data?.conversation_id && !activeIdRef.current) {
        setActiveId(data.conversation_id)
        activeIdRef.current = data.conversation_id
      } else if (type === 'stage') {
        updateLast({ stage: data })
      } else if (type === 'ruling') {
        updateLast({ status: 'done', ruling: data })
      } else if (type === 'done') {
        setBusy(false)
        refreshList()
        requestAnimationFrame(() => inputRef.current?.focus())
      } else if (type === 'error') {
        updateLast({ status: 'error', error: data?.message || 'Something went wrong.', retry: question })
        setBusy(false)
      }
    })
  }

  function retry(question) {
    setMessages((prev) => prev.slice(0, -2))
    ask(question)
  }

  function stop() {
    abortRef.current?.abort()
    setBusy(false)
    setMessages((prev) => {
      const copy = [...prev]
      const last = copy[copy.length - 1]
      if (last?.status === 'pending') {
        copy[copy.length - 1] = { ...last, status: 'error', error: 'Stopped. Ask again when you are ready.', retry: copy[copy.length - 2]?.content }
      }
      return copy
    })
  }

  const empty = messages.length === 0 && !loadingThread

  return (
    <div className="judge-layout">
      <aside className={`judge-history ${historyOpen ? 'is-open' : ''}`} aria-label="Past rulings">
        <div className="judge-history-head">
          <button type="button" className="new-question" onClick={newQuestion}>
            <Plus className="h-4 w-4" /> New question
          </button>
          <button
            type="button"
            className="icon-button md-hidden"
            onClick={() => setHistoryOpen(false)}
            aria-label="Close history"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <nav className="history-list">
          {conversations.length === 0 ? (
            <p className="history-empty">Your rulings will be kept here.</p>
          ) : (
            conversations.map((c) => (
              <div key={c.id} className={`history-item ${c.id === activeId ? 'is-active' : ''}`}>
                <button type="button" className="history-open" onClick={() => openConversation(c.id)}>
                  <span className="history-title">{c.title || 'Untitled question'}</span>
                  <span className="history-date">
                    {new Date(c.updated_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                  </span>
                </button>
                <button
                  type="button"
                  className="history-delete"
                  onClick={() => removeConversation(c.id)}
                  aria-label={`Delete "${c.title || 'Untitled question'}"`}
                  title="Delete"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </nav>
      </aside>
      {historyOpen && <div className="history-scrim" onClick={() => setHistoryOpen(false)} />}

      <section className="judge-main">
        <div className="judge-toolbar">
          <button type="button" className="ghost-button" onClick={() => setHistoryOpen(true)}>
            <History className="h-4 w-4" /> History
          </button>
          {!empty && (
            <button type="button" className="ghost-button" onClick={newQuestion}>
              <Plus className="h-4 w-4" /> New
            </button>
          )}
        </div>

        <div className="judge-scroll" ref={scrollRef}>
          <div className="judge-column">
            {empty ? (
              <Intro crDate={crDate} onAsk={ask} />
            ) : (
              <>
                {loadingThread && <p className="stage-line">Opening the conversation…</p>}
                {messages.map((m, i) =>
                  m.role === 'user' ? (
                    <p key={`${activeId || "new"}-${i}`} className="question">{m.content}</p>
                  ) : m.status === 'pending' ? (
                    <p key={`${activeId || "new"}-${i}`} className="stage-line" role="status">
                      <span className="stage-dot" aria-hidden="true" />
                      {stageText(m.stage)}
                    </p>
                  ) : m.status === 'error' ? (
                    <div key={`${activeId || "new"}-${i}`} className="ruling ruling--error" role="alert">
                      <p>{m.error}</p>
                      {m.retry && (
                        <button type="button" className="ghost-button" onClick={() => retry(m.retry)}>
                          Ask again
                        </button>
                      )}
                    </div>
                  ) : (
                    <RulingCard
                      key={`${activeId || "new"}-${i}`}
                      ruling={m.ruling}
                      onAsk={i === messages.length - 1 && !busy ? ask : undefined}
                    />
                  ),
                )}
              </>
            )}
          </div>
        </div>

        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault()
            ask(input)
          }}
        >
          <label htmlFor="judge-input" className="sr-only">
            Your rules question
          </label>
          <textarea
            id="judge-input"
            ref={inputRef}
            rows={1}
            value={input}
            onChange={(e) => {
              setInput(e.target.value)
              e.target.style.height = 'auto'
              e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px`
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                ask(input)
              }
            }}
            placeholder={activeId ? 'Ask a follow-up…' : 'Describe the situation or ask about a card interaction'}
            autoFocus
          />
          {busy ? (
            <button type="button" className="ask-button is-stop" onClick={stop}>
              Stop
            </button>
          ) : (
            <button type="submit" className="ask-button" disabled={!input.trim()}>
              Ask
            </button>
          )}
        </form>
      </section>
    </div>
  )
}

function Intro({ crDate, onAsk }) {
  return (
    <div className="intro">
      <h1 className="intro-title">Ask a rules question.</h1>
      <p className="intro-sub">
        You get a ruling first, then the steps behind it, then the exact rules it rests on. Name the cards and the
        situation, and Stack Sage reads their current Oracle text and official rulings.
      </p>
      <ul className="examples">
        {EXAMPLES.map((q) => (
          <li key={q}>
            <button type="button" onClick={() => onAsk(q)}>
              {q}
            </button>
          </li>
        ))}
      </ul>
      <p className="intro-foot">
        Rulings follow the Comprehensive Rules{crDate ? ` effective ${crDate}` : ''} and Oracle text from Scryfall.
      </p>
    </div>
  )
}
