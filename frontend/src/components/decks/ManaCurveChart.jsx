import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'

const BAR_COLOR = 'hsl(40, 52%, 54%)'   // --primary gold
const BAR_HOVER = 'hsl(40, 52%, 70%)'

/**
 * Builds mana curve data from the mainboard card list.
 * Cards with type_line containing "Land" are excluded.
 * CMC 7+ are bucketed as "7+".
 *
 * @param {Array} cards  DeckCardResponse[]
 */
function buildCurveData(cards) {
  const buckets = { 0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, '7+': 0 }
  for (const card of cards) {
    if (card.board !== 'main') continue
    if (card.type_line?.includes('Land')) continue
    if (card.cmc == null) continue
    const cmc = Math.floor(card.cmc)
    const key = cmc >= 7 ? '7+' : cmc
    buckets[key] = (buckets[key] ?? 0) + card.quantity
  }
  return Object.entries(buckets).map(([cmc, count]) => ({ cmc: String(cmc), count }))
}

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded border border-border bg-popover px-2 py-1 text-xs shadow-md">
      <span className="text-muted-foreground">CMC {label}: </span>
      <span className="font-medium text-foreground">{payload[0].value} cards</span>
    </div>
  )
}

export default function ManaCurveChart({ cards }) {
  const data = buildCurveData(cards)
  const maxCount = Math.max(...data.map((d) => d.count), 1)

  return (
    <div className="w-full">
      <p className="text-xs font-medium text-muted-foreground mb-2 uppercase tracking-wider">
        Mana Curve
      </p>
      <ResponsiveContainer width="100%" height={120}>
        <BarChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
          <XAxis
            dataKey="cmc"
            tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            domain={[0, maxCount]}
            tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 10 }}
            axisLine={false}
            tickLine={false}
            allowDecimals={false}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ fill: 'hsl(var(--secondary))' }} />
          <Bar dataKey="count" radius={[3, 3, 0, 0]}>
            {data.map((entry, i) => (
              <Cell key={i} fill={entry.count > 0 ? BAR_COLOR : 'hsl(var(--border))'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
