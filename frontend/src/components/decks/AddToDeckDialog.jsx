import { useEffect, useState } from 'react'
import { addCardToDeck, listDecks } from '@/api/decks'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import ManaCost from '@/components/cards/ManaCost'
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog'
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select'

const SIDEBOARD_CAPS = {
  standard: 15, pioneer: 15, modern: 15, legacy: 15,
  vintage: 15, pauper: 15, commander: 0,
}

/**
 * Dialog to add a specific card to one of the user's decks.
 *
 * Props:
 *   card    — CardSearchItem (from /cards/search response)
 *   open    — boolean
 *   onClose — callback
 */
export default function AddToDeckDialog({ card, open, onClose }) {
  const [decks, setDecks]     = useState([])
  const [deckId, setDeckId]   = useState('')
  const [board, setBoard]     = useState('main')
  const [loading, setLoading] = useState(false)
  const [fetching, setFetching] = useState(false)
  const [error, setError]     = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    if (!open) return
    setFetching(true)
    listDecks()
      .then((d) => {
        setDecks(d)
        if (d.length) setDeckId(d[0].id)
      })
      .catch(() => {})
      .finally(() => setFetching(false))
  }, [open])

  // Reset board when deck changes (commander has no sideboard)
  useEffect(() => {
    const deck = decks.find((d) => d.id === deckId)
    if (deck?.format === 'commander') setBoard('main')
  }, [deckId, decks])

  function handleClose() {
    setError(''); setSuccess(''); setBoard('main')
    onClose()
  }

  async function handleAdd() {
    if (!deckId || !card) return
    setError(''); setSuccess(''); setLoading(true)
    try {
      await addCardToDeck(deckId, {
        scryfall_id: card.scryfall_id,
        card_name:   card.name,
        board,
        quantity:    1,
      })
      setSuccess(`Added to deck!`)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const activeDeck = decks.find((d) => d.id === deckId)
  const isCommander = activeDeck?.format === 'commander'
  const sbCap = SIDEBOARD_CAPS[activeDeck?.format]
  const sbDisabled = sbCap === 0

  return (
    <Dialog open={open} onOpenChange={(v) => !v && handleClose()}>
      <DialogContent className="max-w-sm">
        <DialogHeader>
          <DialogTitle>Add to deck</DialogTitle>
        </DialogHeader>

        {/* Card preview */}
        {card && (
          <div className="flex items-center gap-3 rounded-md border border-border bg-secondary/30 px-3 py-2">
            <span className="flex-1 font-medium text-sm text-foreground truncate">{card.name}</span>
            <ManaCost cost={card.mana_cost} size="sm" />
          </div>
        )}

        <div className="space-y-3">
          {/* Deck selector */}
          <div className="space-y-1.5">
            <label className="text-sm font-medium text-foreground">Deck</label>
            {fetching ? (
              <p className="text-xs text-muted-foreground">Loading decks…</p>
            ) : decks.length === 0 ? (
              <p className="text-xs text-muted-foreground">No decks found. Create one first.</p>
            ) : (
              <Select value={deckId} onValueChange={setDeckId}>
                <SelectTrigger>
                  <SelectValue placeholder="Select deck" />
                </SelectTrigger>
                <SelectContent>
                  {decks.map((d) => (
                    <SelectItem key={d.id} value={d.id}>
                      <span className="flex items-center gap-2">
                        {d.name}
                        <Badge variant={d.format} className="capitalize text-xs">{d.format}</Badge>
                      </span>
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </div>

          {/* Board selector */}
          <div className="space-y-1.5">
            <label className="text-sm font-medium text-foreground">Board</label>
            <Select
              value={board}
              onValueChange={setBoard}
              disabled={isCommander}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="main">Main deck</SelectItem>
                <SelectItem value="sideboard" disabled={sbDisabled}>
                  Sideboard{sbDisabled ? ' (not allowed)' : sbCap != null ? ` (max ${sbCap})` : ''}
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {error   && <p className="text-sm text-destructive">{error}</p>}
        {success && <p className="text-sm text-green-400">{success}</p>}

        <DialogFooter>
          <Button variant="outline" onClick={handleClose}>
            {success ? 'Close' : 'Cancel'}
          </Button>
          {!success && (
            <Button onClick={handleAdd} disabled={loading || !deckId || fetching}>
              {loading ? 'Adding…' : 'Add card'}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
