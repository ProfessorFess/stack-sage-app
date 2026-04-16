import { parseMana } from '@/lib/manaParser'
import { cn } from '@/lib/utils'

/**
 * Renders a Scryfall mana cost string using mana-font symbols.
 * Example: "{2}{W}{U}" → three mana pip icons
 */
export default function ManaCost({ cost, className, size = 'default' }) {
  const symbols = parseMana(cost)
  if (!symbols.length) return null

  const sizeClass = { sm: 'ms-sm', default: '', lg: 'ms-lg' }[size] ?? ''

  return (
    <span className={cn('inline-flex items-center gap-0.5', className)}>
      {symbols.map(({ key, symbolClass }) => (
        <i
          key={key}
          className={cn('ms ms-cost ms-shadow', symbolClass, sizeClass)}
          aria-hidden="true"
        />
      ))}
    </span>
  )
}
