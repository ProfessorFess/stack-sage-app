import { useEffect, useRef, useState } from 'react'
import { AnimatePresence } from 'framer-motion'
import { Send, Square } from 'lucide-react'
import { deleteConversation, listConversations, streamChat } from '@/api/chat'
import { Button } from '@/components/ui/button'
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
      { role: 'user',      content: text,  agents: [], isClari: false },
      { role: 'assistant', content: '',    agents: [], isClari: false },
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
      {/* Sidebar — hidden on small screens, shown via sheet on mobile */}
      <div className="hidden md:flex">
        <ConversationSidebar
          conversations={conversations}
          activeId={activeConvId}
          onNew={startNewChat}
          onSelect={selectConversation}
          onDelete={handleDelete}
        />
      </div>

      {/* Main chat area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <ScrollArea className="flex-1 px-4 py-4">
          {messages.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="mx-auto max-w-3xl space-y-4">
              <AnimatePresence initial={false}>
                {messages.map((msg, i) => (
                  <MessageBubble
                    key={i}
                    message={msg}
                    isStreaming={streaming && i === messages.length - 1}
                  />
                ))}
              </AnimatePresence>
              <div ref={bottomRef} />
            </div>
          )}
        </ScrollArea>

        {/* Input row */}
        <div className="border-t border-border bg-background/95 backdrop-blur px-4 py-3">
          <form
            onSubmit={sendMessage}
            className="mx-auto flex max-w-3xl items-end gap-2"
          >
            <div className="relative flex-1">
              <textarea
                ref={inputRef}
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(e) }
                }}
                placeholder={streaming ? 'Waiting for response…' : 'Ask about rules, cards, decks, or the meta…'}
                disabled={streaming}
                className="w-full resize-none rounded-xl border border-border bg-input px-4 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50 max-h-40 overflow-y-auto"
                style={{ minHeight: '42px' }}
              />
            </div>
            {streaming ? (
              <Button type="button" variant="outline" size="icon" onClick={handleStop} title="Stop">
                <Square className="h-4 w-4" />
              </Button>
            ) : (
              <Button type="submit" size="icon" disabled={!input.trim()} title="Send">
                <Send className="h-4 w-4" />
              </Button>
            )}
          </form>
        </div>
      </div>
    </div>
  )
}

function EmptyState() {
  const prompts = [
    'What are the best Standard decks right now?',
    'Explain how the stack works with counterspells',
    'What creatures have flash in Modern?',
    "Analyze my Merfolk deck's weaknesses",
  ]
  return (
    <div className="flex flex-col items-center justify-center h-full py-20 gap-6">
      <div className="text-center">
        <h2 className="text-2xl font-display font-semibold text-primary mb-2">Stack Sage</h2>
        <p className="text-sm text-muted-foreground">Your MTG rules judge, card oracle, and deck advisor</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full max-w-lg">
        {prompts.map((p) => (
          <button
            key={p}
            className="rounded-lg border border-border bg-card/50 px-3 py-2 text-left text-xs text-muted-foreground hover:bg-secondary/60 hover:text-foreground hover:border-primary/30 transition-colors"
          >
            {p}
          </button>
        ))}
      </div>
    </div>
  )
}
