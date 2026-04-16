import { useState } from 'react'
import { motion } from 'framer-motion'
import { ChevronDown, ChevronUp, PlusCircle } from 'lucide-react'
import ManaCost from './ManaCost'
import { LegalityGrid } from './LegalityBadge'
import AddToDeckDialog from '@/components/decks/AddToDeckDialog'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

const COLOR_DOT = {
  W: 'bg-yellow-100 border-yellow-200',
  U: 'bg-blue-500 border-blue-600',
  B: 'bg-purple-900 border-purple-700',
  R: 'bg-red-500 border-red-600',
  G: 'bg-green-600 border-green-700',
}

export default function CardResult({ card }) {
  const [expanded, setExpanded]       = useState(false)
  const [deckDialogOpen, setDeckDialogOpen] = useState(false)

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -2 }}
      transition={{ duration: 0.2 }}
      className="grimoire-card-glow overflow-hidden"
    >
      <div className="flex gap-0">
        {/* Card image */}
        {card.image_uri ? (
          <div className="shrink-0 w-[100px] sm:w-[120px]">
            <img
              src={card.image_uri}
              alt={card.name}
              className="w-full h-full object-cover rounded-l-lg"
              loading="lazy"
            />
          </div>
        ) : (
          <div className="shrink-0 w-[100px] sm:w-[120px] flex items-center justify-center bg-secondary/50 rounded-l-lg">
            <span className="text-xs text-muted-foreground text-center p-2">{card.name}</span>
          </div>
        )}

        {/* Card info */}
        <div className="flex-1 min-w-0 p-3 flex flex-col gap-1.5">
          {/* Name + mana cost */}
          <div className="flex items-start justify-between gap-2">
            <h3 className="font-medium text-foreground leading-tight">{card.name}</h3>
            <ManaCost cost={card.mana_cost} size="sm" className="shrink-0 mt-0.5" />
          </div>

          {/* Type + colors */}
          <div className="flex items-center gap-2">
            {card.type_line && (
              <span className="text-xs text-muted-foreground truncate">{card.type_line}</span>
            )}
            {card.colors?.length > 0 && (
              <div className="flex items-center gap-0.5 shrink-0">
                {card.colors.map((c) => (
                  <span
                    key={c}
                    className={cn('h-3 w-3 rounded-full border', COLOR_DOT[c] ?? 'bg-muted border-border')}
                  />
                ))}
              </div>
            )}
          </div>

          {/* Oracle text (truncated) */}
          {card.oracle_text && (
            <p className={cn(
              'text-xs text-foreground/75 leading-relaxed',
              !expanded && 'line-clamp-2'
            )}>
              {card.oracle_text}
            </p>
          )}

          {/* CMC */}
          {card.cmc != null && (
            <p className="text-xs text-muted-foreground">CMC: {card.cmc}</p>
          )}

          {/* Actions row */}
          <div className="flex items-center gap-2 mt-0.5">
            {Object.keys(card.legalities ?? {}).length > 0 && (
              <button
                onClick={() => setExpanded((v) => !v)}
                className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors"
              >
                {expanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                {expanded ? 'Hide' : 'Show'} legality
              </button>
            )}
            <Button
              variant="outline"
              size="sm"
              className="ml-auto h-7 text-xs"
              onClick={() => setDeckDialogOpen(true)}
            >
              <PlusCircle className="h-3 w-3 mr-1" />
              Add to deck
            </Button>
          </div>

          {/* Legality grid */}
          {expanded && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.15 }}
            >
              <LegalityGrid legalities={card.legalities} />
            </motion.div>
          )}
        </div>
      </div>
      <AddToDeckDialog
        card={card}
        open={deckDialogOpen}
        onClose={() => setDeckDialogOpen(false)}
      />
    </motion.div>
  )
}
