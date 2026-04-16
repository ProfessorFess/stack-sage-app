import { useEffect, useState } from 'react'
import { ArrowLeft, Pencil, Check } from 'lucide-react'
import { motion } from 'framer-motion'
import { getDeck } from '@/api/decks'
import { addCardToDeck, updateDeckCard, removeDeckCard } from '@/api/decks'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import { ScrollArea } from '@/components/ui/scroll-area'
import ManaCurveChart from './ManaCurveChart'
import CardRow from './CardRow'
import AddCardSearch from './AddCardSearch'

/* ── Format constants (mirror backend) ──────────────────────────────────────── */
const SIDEBOARD_CAPS = {
  standard: 15, pioneer: 15, modern: 15, legacy: 15,
  vintage: 15, pauper: 15, commander: 0,
}

/* ── Type grouping ────────────────────────────────────────────────────────── */
const TYPE_ORDER = ['Creature', 'Planeswalker', 'Battle', 'Instant', 'Sorcery', 'Enchantment', 'Artifact', 'Land', 'Other']

function classifyCard(card) {
  const t = card.type_line ?? ''
  if (t.includes('Creature'))     return 'Creature'
  if (t.includes('Planeswalker')) return 'Planeswalker'
  if (t.includes('Battle'))       return 'Battle'
  if (t.includes('Instant'))      return 'Instant'
  if (t.includes('Sorcery'))      return 'Sorcery'
  if (t.includes('Enchantment'))  return 'Enchantment'
  if (t.includes('Artifact'))     return 'Artifact'
  if (t.includes('Land'))         return 'Land'
  return 'Other'
}

function groupCards(cards) {
  const groups = {}
  for (const card of cards) {
    const type = classifyCard(card)
    if (!groups[type]) groups[type] = []
    groups[type].push(card)
  }
  for (const type in groups) {
    groups[type].sort((a, b) => a.card_name.localeCompare(b.card_name))
  }
  return groups
}

function countGroup(cards) {
  return cards.reduce((sum, c) => sum + c.quantity, 0)
}

/* ── Color identity dots ─────────────────────────────────────────────────── */
const COLOR_CLASSES = {
  W: 'bg-yellow-100 border-yellow-200',
  U: 'bg-blue-500 border-blue-600',
  B: 'bg-purple-900 border-purple-700',
  R: 'bg-red-500 border-red-600',
  G: 'bg-green-600 border-green-700',
}

function ColorIdentity({ colors }) {
  if (!colors?.length) return null
  return (
    <div className="flex items-center gap-1">
      {colors.map((c) => (
        <span
          key={c}
          className={`h-3.5 w-3.5 rounded-full border ${COLOR_CLASSES[c] ?? 'bg-muted border-border'}`}
          title={c}
        />
      ))}
    </div>
  )
}

/* ── Board section ────────────────────────────────────────────────────────── */
function BoardSection({ title, cards, editMode, deckId, deckFormat, boardKey, onDeckUpdate, sbCap, sbCount }) {
  const groups = groupCards(cards)

  async function handleIncrement(card) {
    try {
      const updated = await updateDeckCard(deckId, card.id, { quantity: card.quantity + 1 })
      onDeckUpdate(updated)
    } catch (err) {
      alert(err.message)
    }
  }

  async function handleDecrement(card) {
    if (card.quantity <= 1) {
      // Treat as remove
      try {
        const updated = await removeDeckCard(deckId, card.id)
        onDeckUpdate(updated)
      } catch (err) {
        alert(err.message)
      }
    } else {
      try {
        const updated = await updateDeckCard(deckId, card.id, { quantity: card.quantity - 1 })
        onDeckUpdate(updated)
      } catch (err) {
        alert(err.message)
      }
    }
  }

  async function handleRemove(card) {
    try {
      const updated = await removeDeckCard(deckId, card.id)
      onDeckUpdate(updated)
    } catch (err) {
      alert(err.message)
    }
  }

  async function handleAddCard(cardResult, board) {
    const updated = await addCardToDeck(deckId, {
      scryfall_id: cardResult.scryfall_id,
      card_name:   cardResult.name,
      board,
      quantity:    1,
    })
    onDeckUpdate(updated)
  }

  const sbRemaining = sbCap != null ? sbCap - sbCount : null

  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        <h3 className="text-sm font-display font-semibold text-foreground flex items-center gap-2">
          {title}
          <span className="text-xs font-body text-muted-foreground font-normal">
            ({countGroup(cards)})
          </span>
        </h3>
        {editMode && boardKey === 'sideboard' && sbCap != null && (
          <span className="text-xs text-muted-foreground ml-auto">
            {sbRemaining} / {sbCap} remaining
          </span>
        )}
      </div>

      <div className="space-y-4">
        {TYPE_ORDER.filter((t) => groups[t]).map((type) => (
          <div key={type}>
            <div className="flex items-center gap-2 mb-1">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                {type}
              </h4>
              <span className="text-xs text-muted-foreground opacity-60">
                ({countGroup(groups[type])})
              </span>
            </div>
            <div className="space-y-0">
              {groups[type].map((card) => (
                <CardRow
                  key={card.id}
                  card={card}
                  editMode={editMode}
                  onIncrement={() => handleIncrement(card)}
                  onDecrement={() => handleDecrement(card)}
                  onRemove={() => handleRemove(card)}
                />
              ))}
            </div>
          </div>
        ))}
      </div>

      {editMode && (
        <AddCardSearch
          format={deckFormat}
          defaultBoard={boardKey}
          onAdd={handleAddCard}
        />
      )}
    </div>
  )
}

/* ── Main component ──────────────────────────────────────────────────────── */
export default function DeckDetail({ deckId, onBack }) {
  const [deck, setDeck]         = useState(null)
  const [loading, setLoading]   = useState(true)
  const [error, setError]       = useState('')
  const [editMode, setEditMode] = useState(false)

  useEffect(() => {
    setLoading(true)
    getDeck(deckId)
      .then(setDeck)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [deckId])

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <div className="h-6 w-6 rounded-full border-2 border-primary border-t-transparent animate-spin" />
      </div>
    )
  }
  if (error) return <p className="p-4 text-sm text-destructive">{error}</p>
  if (!deck)  return null

  const main      = deck.cards.filter((c) => c.board === 'main')
  const side      = deck.cards.filter((c) => c.board === 'sideboard')
  const commander = deck.cards.filter((c) => c.board === 'commander')
  const allColors = [...new Set(main.flatMap((c) => c.colors ?? []))]

  const sbCap   = SIDEBOARD_CAPS[deck.format] ?? null
  const sbCount = countGroup(side)

  return (
    <motion.div
      initial={{ opacity: 0, x: 12 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.2 }}
      className="flex flex-1 flex-col overflow-hidden"
    >
      {/* Header */}
      <div className="border-b border-border px-4 py-3 flex items-center gap-3">
        <Button variant="ghost" size="icon" onClick={onBack}>
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div className="flex flex-1 items-center gap-3 min-w-0">
          <h2 className="font-display font-semibold text-lg text-foreground truncate">{deck.name}</h2>
          <Badge variant={deck.format} className="hidden sm:flex capitalize shrink-0">
            {deck.format}
          </Badge>
          <ColorIdentity colors={allColors} />
        </div>
        <span className="text-sm text-muted-foreground shrink-0">{deck.card_count} cards</span>
        <Button
          variant={editMode ? 'default' : 'outline'}
          size="sm"
          onClick={() => setEditMode((v) => !v)}
        >
          {editMode
            ? <><Check className="h-3.5 w-3.5" /> Done</>
            : <><Pencil className="h-3.5 w-3.5" /> Edit</>
          }
        </Button>
      </div>

      {/* Body */}
      <div className="flex flex-1 overflow-hidden">
        <ScrollArea className="flex-1 border-r border-border">
          <div className="p-4 max-w-2xl space-y-6">
            {commander.length > 0 && (
              <>
                <BoardSection
                  title="Commander"
                  cards={commander}
                  editMode={editMode}
                  deckId={deckId}
                  deckFormat={deck.format}
                  boardKey="commander"
                  onDeckUpdate={setDeck}
                  sbCap={null}
                  sbCount={0}
                />
                <Separator />
              </>
            )}

            <BoardSection
              title="Main deck"
              cards={main}
              editMode={editMode}
              deckId={deckId}
              deckFormat={deck.format}
              boardKey="main"
              onDeckUpdate={setDeck}
              sbCap={null}
              sbCount={0}
            />

            {(side.length > 0 || (editMode && sbCap !== 0)) && (
              <>
                <Separator />
                <BoardSection
                  title="Sideboard"
                  cards={side}
                  editMode={editMode}
                  deckId={deckId}
                  deckFormat={deck.format}
                  boardKey="sideboard"
                  onDeckUpdate={setDeck}
                  sbCap={sbCap}
                  sbCount={sbCount}
                />
              </>
            )}
          </div>
        </ScrollArea>

        {/* Stats sidebar */}
        <div className="w-64 shrink-0 p-4 space-y-6 hidden lg:block">
          {deck.description && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-1">
                Description
              </p>
              <p className="text-sm text-foreground/80">{deck.description}</p>
            </div>
          )}

          <ManaCurveChart cards={deck.cards} />

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
              Stats
            </p>
            <div className="space-y-1 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Main deck</span>
                <span className="text-foreground">{countGroup(main)}</span>
              </div>
              {sbCap !== 0 && (
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Sideboard</span>
                  <span className="text-foreground">
                    {sbCount}
                    {sbCap != null && (
                      <span className="text-muted-foreground"> / {sbCap}</span>
                    )}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </motion.div>
  )
}
