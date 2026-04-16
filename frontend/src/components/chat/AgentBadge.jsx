import { motion } from 'framer-motion'
import { Search, Scale, BarChart2, Layers } from 'lucide-react'
import { cn } from '@/lib/utils'

const AGENT_CONFIG = {
  'card search':   { icon: Search,   variant: 'card-search',   label: 'Card Search'   },
  'rules judge':   { icon: Scale,    variant: 'rules-judge',   label: 'Rules Judge'   },
  'meta analysis': { icon: BarChart2,variant: 'meta-analysis', label: 'Meta Analysis' },
  'deck builder':  { icon: Layers,   variant: 'deck-builder',  label: 'Deck Builder'  },
}

const VARIANT_CLASSES = {
  'card-search':   'border-blue-500/30 bg-blue-500/10 text-blue-400',
  'rules-judge':   'border-purple-500/30 bg-purple-500/10 text-purple-400',
  'meta-analysis': 'border-amber-500/30 bg-amber-500/10 text-amber-400',
  'deck-builder':  'border-green-500/30 bg-green-500/10 text-green-400',
}

export default function AgentBadge({ agent, isActive = false }) {
  const config = AGENT_CONFIG[agent] ?? {
    icon: Layers,
    variant: 'deck-builder',
    label: agent,
  }
  const Icon = config.icon

  return (
    <motion.span
      initial={{ opacity: 0, scale: 0.7 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ type: 'spring', stiffness: 400, damping: 15 }}
      className={cn(
        'inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium',
        VARIANT_CLASSES[config.variant],
        isActive && 'ring-1 ring-current ring-offset-1 ring-offset-background'
      )}
    >
      <Icon className={cn('h-3 w-3', isActive && 'animate-pulse')} />
      {config.label}
    </motion.span>
  )
}
