import { Trash2 } from 'lucide-react'
import CardHoverPreview from '@/components/cards/CardHoverPreview'
import ManaCost from '@/components/cards/ManaCost'
import { cn } from '@/lib/utils'

export default function CardRow({ card, editMode, onIncrement, onDecrement, onRemove, className }) {
  return (
    <div className={cn(
      'flex items-center gap-2 py-1 px-2 rounded hover:bg-secondary/40 group',
      className
    )}>
      {editMode ? (
        /* Edit mode: -  qty  + */
        <div className="flex items-center gap-1 shrink-0">
          <button
            onClick={onDecrement}
            className="flex h-5 w-5 items-center justify-center rounded text-muted-foreground hover:bg-destructive/20 hover:text-destructive transition-colors text-xs font-bold"
            title="Remove one"
          >
            −
          </button>
          <span className="w-5 text-center text-xs font-mono font-medium text-foreground">
            {card.quantity}
          </span>
          <button
            onClick={onIncrement}
            className="flex h-5 w-5 items-center justify-center rounded text-muted-foreground hover:bg-primary/20 hover:text-primary transition-colors text-xs font-bold"
            title="Add one"
          >
            +
          </button>
        </div>
      ) : (
        /* View mode: plain quantity */
        <span className="w-5 shrink-0 text-right text-xs font-mono font-medium text-muted-foreground">
          {card.quantity}
        </span>
      )}

      {/* Card name */}
      <CardHoverPreview
        imageUri={card.image_uri}
        scryfallId={card.scryfall_id}
        cardName={card.card_name}
        side="right"
      >
        <span className="flex-1 text-sm text-foreground cursor-default hover:text-primary transition-colors truncate">
          {card.card_name}
        </span>
      </CardHoverPreview>

      {/* Mana cost */}
      {card.mana_cost && (
        <ManaCost cost={card.mana_cost} size="sm" className="shrink-0" />
      )}

      {/* Remove button (edit mode only) */}
      {editMode && (
        <button
          onClick={onRemove}
          className="ml-1 shrink-0 rounded p-0.5 text-muted-foreground opacity-0 group-hover:opacity-100 hover:bg-destructive/20 hover:text-destructive transition-all"
          title="Remove card"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  )
}
