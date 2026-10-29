import CardHoverPreview from '@/components/cards/CardHoverPreview'

// "702.19b", "CR 613.4", "rule 510.1c" — capture just the number
const RULE_RE = /\b(\d{3}\.\d+[a-z]?)\b/g

function escapeRe(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

/**
 * Renders judge text with rule numbers as clickable references and the
 * names of cards in the ruling as hover previews.
 */
export default function RichText({ text, cards = [], onRule, activeRule }) {
  if (!text) return null
  const names = cards.map((c) => c.name).filter(Boolean)
  // Also match faces ("Fire // Ice" -> "Fire", "Ice") and short names ("Urborg, Tomb of Yawgmoth" -> "Urborg")
  const faceNames = names.flatMap((n) => {
    const out = n.includes(' // ') ? [n, ...n.split(' // ')] : [n]
    const short = n.split(',')[0]
    if (short !== n && short.length >= 5) out.push(short)
    return out
  })
  const sorted = [...new Set(faceNames)].sort((a, b) => b.length - a.length)
  const cardRe = sorted.length ? new RegExp(`(${sorted.map(escapeRe).join('|')})`, 'g') : null
  const byName = (n) =>
    cards.find((c) => c.name === n || c.name.split(' // ').includes(n) || c.name.split(',')[0] === n)

  const paragraphs = text.split(/\n+/).filter((p) => p.trim())
  return paragraphs.map((para, pi) => (
    <p key={pi} className="ruling-para">
      {tokenize(para, cardRe).map((tok, i) => {
        if (tok.type === 'rule') {
          const isActive = activeRule === tok.value
          return (
            <button
              key={i}
              type="button"
              className={`rule-ref ${isActive ? 'is-active' : ''}`}
              onClick={() => onRule?.(isActive ? null : tok.value)}
              aria-expanded={isActive}
              title={`Show rule ${tok.value}`}
            >
              {tok.value}
            </button>
          )
        }
        if (tok.type === 'card') {
          const card = byName(tok.value)
          return (
            <CardHoverPreview key={i} imageUri={card?.image} cardName={tok.value} side="top">
              <span className="card-ref" tabIndex={0}>{tok.value}</span>
            </CardHoverPreview>
          )
        }
        return <span key={i}>{tok.value}</span>
      })}
    </p>
  ))
}

function tokenize(text, cardRe) {
  const out = []
  let last = 0
  for (const m of text.matchAll(RULE_RE)) {
    if (m.index > last) out.push(...splitCards(text.slice(last, m.index), cardRe))
    out.push({ type: 'rule', value: m[1] })
    last = m.index + m[0].length
  }
  if (last < text.length) out.push(...splitCards(text.slice(last), cardRe))
  return out
}

function splitCards(text, cardRe) {
  if (!cardRe) return [{ type: 'text', value: text }]
  const out = []
  let last = 0
  for (const m of text.matchAll(cardRe)) {
    if (m.index > last) out.push({ type: 'text', value: text.slice(last, m.index) })
    out.push({ type: 'card', value: m[1] })
    last = m.index + m[0].length
  }
  if (last < text.length) out.push({ type: 'text', value: text.slice(last) })
  return out
}
