import { motion } from 'framer-motion'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import AgentBadge from './AgentBadge'
import ClarificationCard from './ClarificationCard'
import TypingIndicator from './TypingIndicator'
import { cn } from '@/lib/utils'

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

export default function MessageBubble({ message, isStreaming }) {
  const { role, content, agents = [], isClari, isError } = message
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
            <div className="chat-prose">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={markdownComponents}
              >
                {content}
              </ReactMarkdown>
            </div>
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
