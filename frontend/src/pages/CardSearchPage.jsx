import { useState } from 'react'
import { Search } from 'lucide-react'
import { AnimatePresence } from 'framer-motion'
import { searchCards } from '@/api/cards'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select'
import CardResult from '@/components/cards/CardResult'

const FORMATS = ['standard', 'pioneer', 'modern', 'legacy', 'vintage', 'commander', 'pauper']

export default function CardSearchPage() {
  const [query, setQuery]     = useState('')
  const [format, setFormat]   = useState('any')
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError]     = useState('')
  const [searched, setSearched] = useState(false)

  async function handleSearch(e) {
    e.preventDefault()
    if (!query.trim()) return
    setError('')
    setLoading(true)
    setSearched(true)
    try {
      setResults(await searchCards(query.trim(), format === 'any' ? null : format))
    } catch (err) {
      setError(err.message)
      setResults([])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      {/* Search bar */}
      <div className="border-b border-border bg-background/95 backdrop-blur px-4 py-3">
        <form
          onSubmit={handleSearch}
          className="mx-auto flex max-w-3xl items-center gap-2"
        >
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder='Scryfall query — e.g. "lightning bolt", t:creature cmc≤2, o:flying'
              className="pl-9"
              autoFocus
            />
          </div>
          <div className="w-36 shrink-0">
            <Select value={format} onValueChange={setFormat}>
              <SelectTrigger>
                <SelectValue placeholder="Any format" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="any">Any format</SelectItem>
                {FORMATS.map((f) => (
                  <SelectItem key={f} value={f} className="capitalize">{f}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button type="submit" disabled={loading || !query.trim()}>
            {loading ? 'Searching…' : 'Search'}
          </Button>
        </form>
      </div>

      {/* Results */}
      <div className="flex-1 overflow-auto px-4 py-4">
        <div className="mx-auto max-w-3xl">
          {error && (
            <p className="text-sm text-destructive py-4">{error}</p>
          )}
          {searched && !loading && !error && results.length === 0 && (
            <p className="text-sm text-muted-foreground py-8 text-center">
              No cards found for "{query}".
            </p>
          )}
          {!searched && (
            <div className="py-16 text-center">
              <p className="text-muted-foreground text-sm mb-2">
                Search the full Scryfall database
              </p>
              <p className="text-xs text-muted-foreground/60">
                Supports full Scryfall syntax: <code className="text-accent">t:creature cmc=2</code>,{' '}
                <code className="text-accent">o:flying f:modern</code>
              </p>
            </div>
          )}
          <div className="space-y-3">
            <AnimatePresence initial={false}>
              {results.map((card) => (
                <CardResult key={card.scryfall_id} card={card} />
              ))}
            </AnimatePresence>
          </div>
        </div>
      </div>
    </div>
  )
}
