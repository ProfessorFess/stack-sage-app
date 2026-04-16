/**
 * Parse a Scryfall mana cost string like "{2}{W}{U}" into an array of
 * mana-font CSS class descriptors.
 *
 * Each element is { key, classes } where `classes` is the string to pass
 * to className on an <i> element alongside the base "ms ms-cost" classes.
 */

const SYMBOL_CLASS = {
  // Colors
  W: 'ms-w', U: 'ms-u', B: 'ms-b', R: 'ms-r', G: 'ms-g',
  C: 'ms-c',   // colorless
  S: 'ms-s',   // snow
  E: 'ms-e',   // energy
  // Variables
  X: 'ms-x', Y: 'ms-y', Z: 'ms-z',
  // Tap / untap
  T: 'ms-tap', Q: 'ms-untap',
  // Phyrexian (generic)
  P: 'ms-p',
  // Numbers 0-20
  0: 'ms-0', 1: 'ms-1', 2: 'ms-2', 3: 'ms-3', 4: 'ms-4',
  5: 'ms-5', 6: 'ms-6', 7: 'ms-7', 8: 'ms-8', 9: 'ms-9',
  10: 'ms-10', 11: 'ms-11', 12: 'ms-12', 13: 'ms-13', 14: 'ms-14',
  15: 'ms-15', 16: 'ms-16', 17: 'ms-17', 18: 'ms-18', 19: 'ms-19',
  20: 'ms-20',
  // Hybrid — {W/U}, {U/B}, {B/R}, {R/G}, {G/W}
  'W/U': 'ms-wu', 'U/B': 'ms-ub', 'B/R': 'ms-br', 'R/G': 'ms-rg', 'G/W': 'ms-gw',
  'W/B': 'ms-wb', 'U/R': 'ms-ur', 'B/G': 'ms-bg', 'R/W': 'ms-rw', 'G/U': 'ms-gu',
  // 2-hybrid
  '2/W': 'ms-2w', '2/U': 'ms-2u', '2/B': 'ms-2b', '2/R': 'ms-2r', '2/G': 'ms-2g',
  // Phyrexian
  'W/P': 'ms-wp', 'U/P': 'ms-up', 'B/P': 'ms-bp', 'R/P': 'ms-rp', 'G/P': 'ms-gp',
  // Colorless hybrids
  'C/W': 'ms-cw', 'C/U': 'ms-cu', 'C/B': 'ms-cb', 'C/R': 'ms-cr', 'C/G': 'ms-cg',
}

/**
 * @param {string | null | undefined} manaCost  e.g. "{2}{W}{U}"
 * @returns {{ key: string, symbolClass: string }[]}
 */
export function parseMana(manaCost) {
  if (!manaCost) return []
  const symbols = []
  const regex = /\{([^}]+)\}/g
  let match
  let index = 0
  while ((match = regex.exec(manaCost)) !== null) {
    const raw = match[1].toUpperCase()
    const symbolClass = SYMBOL_CLASS[raw] ?? 'ms-question'
    symbols.push({ key: `${raw}-${index++}`, symbolClass })
  }
  return symbols
}

/**
 * Returns a color identity class for a mana color letter used in UI accents.
 * @param {string} color  'W' | 'U' | 'B' | 'R' | 'G'
 */
export function manaColorClass(color) {
  const map = {
    W: 'text-yellow-100',
    U: 'text-blue-400',
    B: 'text-purple-300',
    R: 'text-red-400',
    G: 'text-green-400',
    C: 'text-gray-300',
  }
  return map[color?.toUpperCase()] ?? 'text-muted-foreground'
}
