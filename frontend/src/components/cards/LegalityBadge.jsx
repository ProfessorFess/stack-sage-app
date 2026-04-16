import { cn } from '@/lib/utils'

const LEGALITY_STYLES = {
  legal:       'bg-green-500/15 text-green-400 border-green-500/30',
  not_legal:   'bg-gray-500/10 text-muted-foreground border-border line-through',
  banned:      'bg-red-500/15 text-red-400 border-red-500/30',
  restricted:  'bg-yellow-500/15 text-yellow-400 border-yellow-500/30',
}

const LEGALITY_LABEL = {
  legal:      'Legal',
  not_legal:  'Not legal',
  banned:     'Banned',
  restricted: 'Restricted',
}

/**
 * @param {{ format: string, status: string }} props
 */
export default function LegalityBadge({ format, status }) {
  const style = LEGALITY_STYLES[status] ?? LEGALITY_STYLES.not_legal
  const label = LEGALITY_LABEL[status] ?? status
  return (
    <div className={cn('inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs', style)}>
      <span className="capitalize font-medium">{format}</span>
      <span className="opacity-70">·</span>
      <span>{label}</span>
    </div>
  )
}

/**
 * Renders a grid of legality badges from a legalities dict.
 * Only shows formats relevant to competitive play.
 */
const SHOWN_FORMATS = ['standard', 'pioneer', 'modern', 'legacy', 'vintage', 'commander', 'pauper']

export function LegalityGrid({ legalities = {} }) {
  if (!Object.keys(legalities).length) return null
  return (
    <div className="flex flex-wrap gap-1.5">
      {SHOWN_FORMATS.map((fmt) =>
        legalities[fmt] ? (
          <LegalityBadge key={fmt} format={fmt} status={legalities[fmt]} />
        ) : null
      )}
    </div>
  )
}
