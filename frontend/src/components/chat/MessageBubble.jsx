import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronRight } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import AgentBadge from './AgentBadge'
import ClarificationCard from './ClarificationCard'
import TypingIndicator from './TypingIndicator'
import { cn } from '@/lib/utils'

/**
 * Matches the sentinel emitted by synergy_scorer.py when card_embeddings
 * are missing for a newly-released / un-seeded set.
 * Captures the full message between the outer brackets.
 */
const SYNERGY_NOTICE_RE = /\[SYNERGY UNAVAILABLE:[^\]]+\]/g

/**
 * Splits `text` around any SYNERGY_UNAVAILABLE sentinel blocks.
 * Returns an array of { type: 'text'|'notice', value: string }.
 */
function splitSynergyNotices(text) {
  if (!text || !SYNERGY_NOTICE_RE.test(text)) return null
  SYNERGY_NOTICE_RE.lastIndex = 0
  const parts = []
  let last = 0
  let match
  while ((match = SYNERGY_NOTICE_RE.exec(text)) !== null) {
    if (match.index > last) parts.push({ type: 'text', value: text.slice(last, match.index) })
    // Strip outer brackets for display
    parts.push({ type: 'notice', value: match[0].slice(1, -1) })
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push({ type: 'text', value: text.slice(last) })
  return parts
}

function SynergyNoticeCallout({ message }) {
  // Strip the "SYNERGY UNAVAILABLE: " prefix to get the human-readable hint
  const body = message.replace(/^SYNERGY UNAVAILABLE:\s*/, '')
  return (
    <motion.div
      initial={{ opacity: 0, y: 3 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="log-synergy-notice"
    >
      <p className="log-synergy-notice-label">⚠ Synergy Estimate</p>
      <p className="text-xs leading-relaxed opacity-80">{body}</p>
    </motion.div>
  )
}

/** Regex for CR rule citations: 100.1, 702.1a, 120.3b */
const CR_PATTERN = /\b([1-9]\d{2}\.\d+[a-z]*)\b/g

function annotateCR(text) {
  if (!text || typeof text !== 'string') return text
  const parts = text.split(CR_PATTERN)
  if (parts.length === 1) return text
  return parts.map((part, i) =>
    CR_PATTERN.test(part)
      ? <CRCitationSpan key={i} citation={part} />
      : part
  )
}

function CRCitationSpan({ citation }) {
  return (
    <span className="cr-citation" title={`Comprehensive Rules §${citation}`}>
      CR {citation}
    </span>
  )
}

const markdownComponents = {
  p: ({ children }) => <p>{processChildren(children)}</p>,
  li: ({ children }) => <li>{processChildren(children)}</li>,
  code: ({ inline, children }) =>
    inline ? <code>{children}</code> : <code>{children}</code>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
  ),
}

function processChildren(children) {
  if (typeof children === 'string') return annotateCR(children)
  if (!Array.isArray(children)) return children
  return children.map((child, i) =>
    typeof child === 'string' ? <span key={i}>{annotateCR(child)}</span> : child
  )
}

const entryVariants = {
  initial: { opacity: 0, y: 6 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.18, ease: 'easeOut' } },
}

const CR_CHIP_PATTERN = /^(?:CR\s+)?\d{3}\.\d+[a-z]*$/i

function CitationChips({ citations }) {
  if (!citations?.length) return null
  return (
    <div className="flex flex-wrap items-center gap-1.5" style={{ paddingTop: '0.25rem' }}>
      {citations.map((c, i) => {
        if (CR_CHIP_PATTERN.test(c)) {
          const num = c.replace(/^CR\s+/i, '')
          return (
            <span
              key={i}
              className="cr-citation"
              title={`Comprehensive Rules §${num}`}
            >
              CR {num}
            </span>
          )
        }
        return (
          <span key={i} className="citation-chip" title={c}>
            {c}
          </span>
        )
      })}
    </div>
  )
}

function ReasoningDisclosure({ reasoning }) {
  const [open, setOpen] = useState(false)
  if (!reasoning) return null
  return (
    <div style={{ paddingTop: '0.5rem' }}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="reasoning-toggle"
        aria-expanded={open}
      >
        <ChevronRight
          className="h-3 w-3"
          style={{
            transform: open ? 'rotate(90deg)' : 'rotate(0deg)',
            transition: 'transform 120ms ease',
          }}
        />
        <span>{open ? 'Hide reasoning' : 'Show reasoning'}</span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            key="reasoning"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
            style={{ overflow: 'hidden' }}
          >
            <div className="reasoning-block chat-prose">
              <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                {reasoning}
              </ReactMarkdown>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default function MessageBubble({ message, isStreaming }) {
  const { role, content, agents = [], isClari, isError, citations = [], reasoning = '' } = message
  const isUser = role === 'user'

  if (isUser) {
    return (
      <motion.div
        variants={entryVariants}
        initial="initial"
        animate="animate"
        className="flex flex-col gap-0.5 py-2"
      >
        <span className="log-user-label">USER ›</span>
        <p className="text-sm leading-relaxed text-foreground/80 pl-0 whitespace-pre-wrap">
          {content}
        </p>
      </motion.div>
    )
  }

  // Assistant entry — Judge's Log style
  return (
    <motion.div
      variants={entryVariants}
      initial="initial"
      animate="animate"
      className="flex flex-col gap-2 py-2"
    >
      {/* Agent stack — shown above the rail */}
      {agents.length > 0 && (
        <AgentStack agents={agents} isStreaming={isStreaming} />
      )}

      {/* Content rail */}
      {isClari ? (
        <ClarificationCard question={content} />
      ) : (
        <div className={cn(isError ? 'log-rail-error' : 'log-rail')}>
          {!content && isStreaming ? (
            <TypingIndicator />
          ) : isError ? (
            <pre className="text-xs text-destructive font-mono whitespace-pre-wrap overflow-x-auto leading-relaxed">
              {content}
            </pre>
          ) : (
            <>
              <div className="chat-prose">
                {(() => {
                  const parts = splitSynergyNotices(content)
                  if (!parts) {
                    return (
                      <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                        {content}
                      </ReactMarkdown>
                    )
                  }
                  return parts.map((part, i) =>
                    part.type === 'notice' ? (
                      <SynergyNoticeCallout key={i} message={part.value} />
                    ) : (
                      <ReactMarkdown key={i} remarkPlugins={[remarkGfm]} components={markdownComponents}>
                        {part.value}
                      </ReactMarkdown>
                    )
                  )
                })()}
              </div>
              <CitationChips citations={citations} />
              <ReasoningDisclosure reasoning={reasoning} />
            </>
          )}
        </div>
      )}
    </motion.div>
  )
}

/** Renders agent badges as overlapping stacked cards */
function AgentStack({ agents, isStreaming }) {
  return (
    <div className="flex items-center" style={{ paddingLeft: '1rem' }}>
      {agents.map((agent, i) => {
        const isActive = isStreaming && i === agents.length - 1
        const isLast = i === agents.length - 1
        return (
          <motion.div
            key={agent}
            initial={{ opacity: 0, x: -6, scale: 0.9 }}
            animate={{
              opacity: 1,
              x: 0,
              scale: 1,
              y: isActive ? -3 : 0,
            }}
            transition={{
              delay: i * 0.06,
              type: 'spring',
              stiffness: 400,
              damping: 18,
            }}
            style={{
              marginLeft: i > 0 ? '-6px' : 0,
              zIndex: i + 1,
              position: 'relative',
            }}
          >
            <AgentBadge agent={agent} isActive={isActive} isLast={isLast} />
          </motion.div>
        )
      })}
    </div>
  )
}
