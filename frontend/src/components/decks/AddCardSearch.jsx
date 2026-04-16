import { useEffect, useRef, useState } from 'react'
import { Plus, Loader2 } from 'lucide-react'
import { searchCards } from '@/api/cards'
import { Button } from '@/components/ui/button'
import ManaCost from '@/components/cards/ManaCost'
import { cn } from '@/lib/utils'

const BOARDS = [
  { value: 'main',      label: 'Main'      },
  { value: 'sideboard', label: 'Sideboard' },
]

/**
 * Inline card search + add widget used within DeckDetail edit mode.
 *
 * Props:
 *   format       — deck format, used to hide sideboard option for commander
 *   defaultBoard — which board to pre-select ('main' | 'sideboard')
 *   onAdd(card, board) — called when user confirms adding a card
 *   disabled     — disables all interaction
 */
export default function AddCardSearch({ format, defaultBoard = 'main', onAdd, disabled }) {
  const [query, setQuery]           = useState('')
  const [results, setResults]       = useState([])
  const [open, setOpen]             = useState(false)
  const [searching, setSearching]   = useState(false)
  const [selected, setSelected]     = useState(null)
  const [board, setBoard]           = useState(defaultBoard)
  const [error, setError]           = useState('')
  const containerRef                = useRef(null)
  const inputRef                    = useRef(null)

  // Debounced search
  useEffect(() => {
    if (query.length < 2) { setResults([]); setOpen(false); return }
    const timer = setTimeout(async () => {
      setSearching(true)
      try {
        const res = await searchCards(query)
        setResults(res.slice(0, 8))
        setOpen(true)
      } catch { /* silent */ } finally {
        setSearching(false)
      }
    }, 300)
    return () => clearTimeout(timer)
  }, [query])

  // Close dropdown on outside click
  useEffect(() => {
    function handler(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  function handleSelect(card) {
    setSelected(card)
    setQuery(card.name)
    setOpen(false)
    setError('')
  }

  async function handleAdd() {
    if (!selected) return
    setError('')
    try {
      await onAdd(selected, board)
      // Reset after successful add
      setSelected(null)
      setQuery('')
      inputRef.current?.focus()
    } catch (err) {
      setError(err.message)
    }
  }

  const availableBoards = format === 'commander'
    ? BOARDS.filter((b) => b.value !== 'sideboard')
    : BOARDS

  return (
    <div ref={containerRef} className="mt-3">
      <div className="flex items-center gap-2">
        {/* Search input */}
        <div className="relative flex-1">
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => { setQuery(e.target.value); setSelected(null) }}
            onFocus={() => results.length > 0 && setOpen(true)}
            placeholder="Search card name…"
            disabled={disabled}
            className={cn(
              'w-full rounded-md border border-border bg-input px-3 py-1.5 text-sm text-foreground',
              'placeholder:text-muted-foreground',
              'focus:outline-none focus:ring-1 focus:ring-ring',
              'disabled:opacity-50',
            )}
          />
          {searching && (
            <Loader2 className="absolute right-2 top-1/2 -translate-y-1/2 h-3.5 w-3.5 animate-spin text-muted-foreground" />
          )}

          {/* Dropdown */}
          {open && results.length > 0 && (
            <div className="absolute left-0 right-0 top-full z-50 mt-1 rounded-md border border-border bg-popover shadow-lg overflow-hidden">
              {results.map((card) => (
                <button
                  key={card.scryfall_id}
                  type="button"
                  className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-secondary transition-colors"
                  onMouseDown={(e) => { e.preventDefault(); handleSelect(card) }}
                >
                  <span className="truncate text-foreground">{card.name}</span>
                  <ManaCost cost={card.mana_cost} size="sm" className="shrink-0" />
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Board selector */}
        {availableBoards.length > 1 && (
          <select
            value={board}
            onChange={(e) => setBoard(e.target.value)}
            disabled={disabled}
            className="h-8 rounded-md border border-border bg-input px-2 text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50"
          >
            {availableBoards.map((b) => (
              <option key={b.value} value={b.value}>{b.label}</option>
            ))}
          </select>
        )}

        {/* Add button */}
        <Button
          type="button"
          size="sm"
          disabled={!selected || disabled}
          onClick={handleAdd}
          className="shrink-0"
        >
          <Plus className="h-3.5 w-3.5" />
          Add
        </Button>
      </div>

      {error && <p className="mt-1 text-xs text-destructive">{error}</p>}
    </div>
  )
}
