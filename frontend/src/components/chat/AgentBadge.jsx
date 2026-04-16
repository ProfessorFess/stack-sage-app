import { motion } from 'framer-motion'
import { Search, Scale, BarChart2, Layers } from 'lucide-react'
import { cn } from '@/lib/utils'

const AGENT_CONFIG = {
  'card search':   { icon: Search,    label: 'CARD SEARCH',   color: 'blue'   },
  'rules judge':   { icon: Scale,     label: 'RULES JUDGE',   color: 'purple' },
  'meta analysis': { icon: BarChart2, label: 'META ANALYSIS', color: 'amber'  },
  'deck builder':  { icon: Layers,    label: 'DECK BUILDER',  color: 'green'  },
}

const COLOR_STYLES = {
  blue:   { border: 'hsl(217 91% 60% / 0.35)', bg: 'hsl(217 91% 60% / 0.08)', text: 'hsl(217 91% 70%)', glow: 'hsl(217 91% 60% / 0.4)' },
  purple: { border: 'hsl(255 60% 65% / 0.35)', bg: 'hsl(255 60% 65% / 0.08)', text: 'hsl(255 60% 75%)', glow: 'hsl(255 60% 65% / 0.4)' },
  amber:  { border: 'hsl(40 52% 54% / 0.35)',  bg: 'hsl(40 52% 54% / 0.08)',  text: 'hsl(40 52% 65%)',  glow: 'hsl(40 52% 54% / 0.4)'  },
  green:  { border: 'hsl(142 70% 45% / 0.35)', bg: 'hsl(142 70% 45% / 0.08)', text: 'hsl(142 70% 55%)', glow: 'hsl(142 70% 45% / 0.4)' },
}

export default function AgentBadge({ agent, isActive = false }) {
  const config = AGENT_CONFIG[agent] ?? {
    icon: Layers,
    label: agent.toUpperCase(),
    color: 'amber',
  }
  const Icon = config.icon
  const styles = COLOR_STYLES[config.color]

  return (
    <span
      className="inline-flex items-center gap-1.5 px-2 py-1"
      style={{
        background: styles.bg,
        border: `1px solid ${styles.border}`,
        borderRadius: '2px',
        color: styles.text,
        boxShadow: isActive
          ? `0 -3px 10px ${styles.glow}, 0 0 0 1px ${styles.border}`
          : `0 1px 3px hsl(var(--background) / 0.5)`,
        transition: 'box-shadow 0.2s ease',
      }}
    >
      <Icon
        className={cn('h-3 w-3 shrink-0')}
        style={{
          opacity: isActive ? 1 : 0.7,
          animation: isActive ? 'pulse 1.2s ease-in-out infinite' : 'none',
        }}
      />
      <span
        style={{
          fontFamily: 'var(--font-mono, "JetBrains Mono", monospace)',
          fontSize: '10px',
          letterSpacing: '0.1em',
          fontWeight: 500,
        }}
      >
        {config.label}
      </span>
      {isActive && (
        <motion.span
          animate={{ opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: 'easeInOut' }}
          style={{
            display: 'inline-block',
            width: '5px',
            height: '5px',
            borderRadius: '50%',
            background: styles.text,
            marginLeft: '2px',
          }}
        />
      )}
    </span>
  )
}
