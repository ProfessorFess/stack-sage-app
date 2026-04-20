import { useEffect, useRef, useState } from 'react'
import { AnimatePresence } from 'framer-motion'
import { Send, Square } from 'lucide-react'
import { deleteConversation, listConversations, streamChat } from '@/api/chat'
import { ScrollArea } from '@/components/ui/scroll-area'
import ConversationSidebar from '@/components/chat/ConversationSidebar'
import MessageBubble from '@/components/chat/MessageBubble'

export default function ChatPage() {
  const [conversations, setConversations] = useState([])
  const [activeConvId, setActiveConvId]   = useState(null)
  const [messages, setMessages]           = useState([])
  const [input, setInput]                 = useState('')
  const [streaming, setStreaming]         = useState(false)
  const abortRef  = useRef(null)
  const bottomRef = useRef(null)
  const inputRef  = useRef(null)

  useEffect(() => { loadConversations() }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function loadConversations() {
    try { setConversations(await listConversations()) } catch { /* non-fatal */ }
  }

  function startNewChat() {
    abortRef.current?.abort()
    setActiveConvId(null)
    setMessages([])
    inputRef.current?.focus()
  }

  function selectConversation(conv) {
    abortRef.current?.abort()
    setActiveConvId(conv.id)
    setMessages([])
    inputRef.current?.focus()
  }

  async function handleDelete(id) {
    await deleteConversation(id).catch(() => {})
    setConversations((prev) => prev.filter((c) => c.id !== id))
    if (activeConvId === id) startNewChat()
  }

  async function sendMessage(e) {
    e.preventDefault()
    const text = input.trim()
    if (!text || streaming) return

    setInput('')
    setStreaming(true)

    setMessages((prev) => [
      ...prev,
      { role: 'user',      content: text, agents: [], isClari: false },
      { role: 'assistant', content: '',   agents: [], isClari: false, citations: [], reasoning: '' },
    ])

    const ctrl = streamChat(text, activeConvId, ({ type, data }) => {
      switch (type) {
        case 'agent_started':
          setMessages((prev) => {
            const copy = [...prev]
            const last = { ...copy[copy.length - 1] }
            last.agents = [...(last.agents || []), data.agent]
            copy[copy.length - 1] = last
            return copy
          })
          break

        case 'token':
          setMessages((prev) => {
            const copy = [...prev]
            const last = { ...copy[copy.length - 1] }
            last.content += data.content
            copy[copy.length - 1] = last
            return copy
          })
          break

        case 'detail':
          setMessages((prev) => {
            const copy = [...prev]
            const last = { ...copy[copy.length - 1] }
            last.citations = data.citations || []
            last.reasoning = data.reasoning || ''
            copy[copy.length - 1] = last
            return copy
          })
          break

        case 'clarification':
          setMessages((prev) => {
            const copy = [...prev]
            const last = { ...copy[copy.length - 1] }
            last.content = data.question
            last.isClari = true
            copy[copy.length - 1] = last
            return copy
          })
          if (data.conversation_id && !activeConvId) {
            setActiveConvId(data.conversation_id)
            loadConversations()
          }
          setStreaming(false)
          break

        case 'done':
          if (data.conversation_id && !activeConvId) {
            setActiveConvId(data.conversation_id)
            loadConversations()
          }
          setStreaming(false)
          break

        case 'error':
          setMessages((prev) => {
            const copy = [...prev]
            const last = { ...copy[copy.length - 1] }
            last.content = data.message || 'Stream error'
            last.isError = true
            copy[copy.length - 1] = last
            return copy
          })
          setStreaming(false)
          break
      }
    })

    abortRef.current = ctrl
  }

  function handleStop() {
    abortRef.current?.abort()
    setStreaming(false)
  }

  return (
    <div className="flex flex-1 overflow-hidden">
      {/* Sidebar */}
      <div className="hidden md:flex">
        <ConversationSidebar
          conversations={conversations}
          activeId={activeConvId}
          onNew={startNewChat}
          onSelect={selectConversation}
          onDelete={handleDelete}
        />
      </div>

      {/* Main judge log area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <ScrollArea className="flex-1 py-4" style={{ paddingLeft: '1.5rem', paddingRight: '10%' }}>
          {messages.length === 0 ? (
            <EmptyState onPrompt={(p) => { setInput(p); inputRef.current?.focus() }} />
          ) : (
            <div className="flex flex-col" style={{ maxWidth: '860px' }}>
              <AnimatePresence initial={false}>
                {messages.map((msg, i) => (
                  <MessageBubble
                    key={i}
                    message={msg}
                    isStreaming={streaming && i === messages.length - 1}
                  />
                ))}
              </AnimatePresence>
              <div ref={bottomRef} className="h-4" />
            </div>
          )}
        </ScrollArea>

        {/* Input — left-rail style */}
        <div
          className="bg-background/95 backdrop-blur px-6 py-4"
          style={{ borderTop: '1px solid hsl(var(--border) / 0.5)' }}
        >
          <form
            onSubmit={sendMessage}
            className="flex items-end gap-3"
            style={{ maxWidth: '860px' }}
          >
            <div className="relative flex-1">
              {/* Continuous left-rail border on the input */}
              <div
                style={{
                  position: 'absolute',
                  left: 0,
                  top: 0,
                  bottom: 0,
                  width: '2px',
                  background: streaming
                    ? 'hsl(var(--accent) / 0.6)'
                    : 'hsl(var(--primary) / 0.4)',
                  transition: 'background 0.3s ease',
                }}
              />
              <textarea
                ref={inputRef}
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(e) }
                }}
                placeholder={streaming ? 'Awaiting resolution…' : 'Cast a query — rules, cards, decks, meta…'}
                disabled={streaming}
                className="w-full resize-none bg-input text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-0 disabled:opacity-50 max-h-40 overflow-y-auto"
                style={{
                  minHeight: '42px',
                  paddingLeft: '1rem',
                  paddingRight: '0.75rem',
                  paddingTop: '0.625rem',
                  paddingBottom: '0.625rem',
                  border: '1px solid hsl(var(--border) / 0.6)',
                  borderLeft: 'none',
                  borderRadius: '0 2px 2px 0',
                  fontFamily: 'Inter, sans-serif',
                }}
              />
            </div>

            {streaming ? (
              <button
                type="button"
                onClick={handleStop}
                title="Interrupt"
                className="btn-tap shrink-0 flex items-center justify-center border border-destructive/40 bg-destructive/10 text-destructive hover:bg-destructive/20 transition-colors"
                style={{ width: '38px', height: '38px', borderRadius: '2px' }}
              >
                <Square className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button
                type="submit"
                disabled={!input.trim()}
                title="Send"
                className="btn-tap shrink-0 flex items-center justify-center border border-primary/40 bg-primary/10 text-primary hover:bg-primary/20 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                style={{ width: '38px', height: '38px', borderRadius: '2px' }}
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            )}
          </form>

          <p
            className="mt-2 ui-label opacity-40"
            style={{ paddingLeft: '1rem', maxWidth: '860px' }}
          >
            Enter to send · Shift+Enter for newline
          </p>
        </div>
      </div>
    </div>
  )
}

function EmptyState({ onPrompt }) {
  const prompts = [
    'What are the best Standard decks right now?',
    'Explain how the stack works with counterspells',
    'What creatures have flash in Modern?',
    "Analyze my Merfolk deck's weaknesses",
  ]

  return (
    <div className="flex flex-col gap-8 py-16" style={{ maxWidth: '640px' }}>
      <div>
        <h2
          className="font-display text-3xl font-semibold tracking-wide mb-1"
          style={{ color: 'hsl(var(--primary))' }}
        >
          Stack Sage
        </h2>
        <p
          style={{
            fontFamily: '"JetBrains Mono", monospace',
            fontSize: '11px',
            letterSpacing: '0.1em',
            color: 'hsl(var(--muted-foreground))',
            textTransform: 'uppercase',
          }}
        >
          Rules Judge · Card Oracle · Deck Advisor
        </p>
      </div>

      <div>
        <p className="ui-label mb-3">Suggested queries</p>
        <div className="flex flex-col gap-1.5">
          {prompts.map((p) => (
            <button
              key={p}
              onClick={() => onPrompt(p)}
              className="btn-tap text-left text-xs text-muted-foreground hover:text-foreground transition-colors py-2 px-3"
              style={{
                border: '1px solid hsl(var(--border) / 0.5)',
                borderLeft: '2px solid hsl(var(--primary) / 0.25)',
                borderRadius: '0 2px 2px 0',
                background: 'hsl(var(--card) / 0.4)',
              }}
            >
              {p}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
