import * as React from 'react'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

/**
 * Wraps children in a tooltip that shows a card image preview on hover.
 *
 * Props:
 *   imageUri   — direct image URL (preferred, from API)
 *   scryfallId — fallback for constructing CDN URL when imageUri is null
 *   cardName   — used as alt text
 *   side       — tooltip side ("top" | "right" | "left" | "bottom")
 */
export default function CardHoverPreview({ children, imageUri, scryfallId, cardName, side = 'right' }) {
  const src = imageUri || (scryfallId ? buildScryfallUrl(scryfallId) : null)
  if (!src) return <>{children}</>

  return (
    <Tooltip delayDuration={300}>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent
        side={side}
        sideOffset={8}
        className="p-0 border-0 bg-transparent shadow-2xl"
      >
        <img
          src={src}
          alt={cardName ?? 'Card preview'}
          className="w-[200px] rounded-xl shadow-[0_8px_32px_rgba(0,0,0,0.7)]"
          loading="lazy"
        />
      </TooltipContent>
    </Tooltip>
  )
}

/**
 * Construct a Scryfall CDN image URL from a UUID-format scryfall_id.
 * Pattern: https://cards.scryfall.io/normal/front/{char1}/{char2}/{uuid}.jpg
 */
function buildScryfallUrl(scryfallId) {
  if (!scryfallId || scryfallId.length < 2) return null
  const c1 = scryfallId[0]
  const c2 = scryfallId[1]
  return `https://cards.scryfall.io/normal/front/${c1}/${c2}/${scryfallId}.jpg`
}
