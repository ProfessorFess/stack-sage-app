import { motion } from 'framer-motion'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import AgentBadge from './AgentBadge'
import ClarificationCard from './ClarificationCard'
import TypingIndicator from './TypingIndicator'
import { cn } from '@/lib/utils'

/** Regex for CR rule citations: 100.1, 702.1a, 120.3b */
const CR_PATTERN = /\b([1-9]\d{2}\.\d+[a-z]*)\b/g

/** Inject <CRCitation> spans into a plain text node */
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
    <span className="cr-citation" title={`CR ${citation}`}>
      CR {citation}
    </span>
  )
}

/** Custom markdown component overrides */
const markdownComponents = {
  // Annotate CR citations inside paragraphs
  p: ({ children }) => (
    <p>{processChildren(children)}</p>
  ),
  li: ({ children }) => (
    <li>{processChildren(children)}</li>
  ),
  // Inline code → styled
  code: ({ inline, children }) =>
    inline
      ? <code>{children}</code>
      : <code>{children}</code>,
  // Links open in new tab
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

const bubbleVariants = {
  initial: { opacity: 0, y: 8, scale: 0.98 },
  animate: { opacity: 1, y: 0, scale: 1, transition: { duration: 0.2, ease: 'easeOut' } },
}

export default function MessageBubble({ message, isStreaming }) {
  const { role, content, agents = [], isClari, isError } = message
  const isUser = role === 'user'
  const isLastAssistant = role === 'assistant'

  return (
    <motion.div
      variants={bubbleVariants}
      initial="initial"
      animate="animate"
      className={cn('flex w-full', isUser ? 'justify-end' : 'justify-start')}
    >
      <div className={cn('flex max-w-[85%] flex-col gap-1.5', isUser && 'items-end')}>
        {/* Agent badges — shown above assistant messages */}
        {!isUser && agents.length > 0 && (
          <div className="flex flex-wrap gap-1.5 px-1">
            {agents.map((agent, i) => (
              <AgentBadge
                key={agent}
                agent={agent}
                isActive={isStreaming && i === agents.length - 1}
              />
            ))}
          </div>
        )}

        {/* Bubble */}
        {isClari ? (
          <ClarificationCard question={content} />
        ) : (
          <div
            className={cn(
              'rounded-2xl px-4 py-2.5 text-sm',
              isUser
                ? 'rounded-tr-sm bg-primary/15 border border-primary/25 text-foreground'
                : 'rounded-tl-sm grimoire-card border border-border',
              isError && 'border-destructive/40 bg-destructive/5'
            )}
          >
            {isLastAssistant && !content && isStreaming ? (
              <TypingIndicator />
            ) : isUser ? (
              <p className="leading-relaxed whitespace-pre-wrap">{content}</p>
            ) : isError ? (
              <pre className="text-xs text-destructive font-mono whitespace-pre-wrap overflow-x-auto">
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
      </div>
    </motion.div>
  )
}
