import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Upload, Trash2, ChevronRight } from 'lucide-react'
import { createDeck, deleteDeck, importDeck } from '@/api/decks'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog'
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select'

const FORMATS = ['standard', 'pioneer', 'modern', 'legacy', 'vintage', 'commander', 'pauper']

/* ── Deck row ─────────────────────────────────────────────────────────────── */
function DeckRow({ deck, onSelect, onDelete }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -6 }}
      transition={{ duration: 0.15 }}
      className="group flex items-center gap-3 rounded-lg border border-border bg-card/60 px-4 py-3 cursor-pointer hover:bg-secondary/40 hover:border-primary/20 transition-all"
      onClick={() => onSelect(deck.id)}
    >
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-medium text-foreground truncate">{deck.name}</span>
          <Badge variant={deck.format} className="capitalize shrink-0 hidden sm:flex text-xs">
            {deck.format}
          </Badge>
        </div>
        <p className="text-xs text-muted-foreground mt-0.5">
          {deck.card_count} cards
          {deck.description && ` · ${deck.description}`}
        </p>
      </div>
      <div className="flex items-center gap-1 shrink-0">
        <button
          className="rounded p-1.5 opacity-0 group-hover:opacity-100 hover:bg-destructive/20 hover:text-destructive transition-all text-muted-foreground"
          title="Delete"
          onClick={(e) => { e.stopPropagation(); onDelete(deck.id) }}
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
        <ChevronRight className="h-4 w-4 text-muted-foreground opacity-50 group-hover:opacity-100 transition-opacity" />
      </div>
    </motion.div>
  )
}

/* ── Create dialog ────────────────────────────────────────────────────────── */
function CreateDialog({ open, onClose, onCreated }) {
  const [name, setName]       = useState('')
  const [format, setFormat]   = useState('standard')
  const [desc, setDesc]       = useState('')
  const [error, setError]     = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const deck = await createDeck({ name, format, description: desc || null })
      onCreated(deck)
      setName(''); setFormat('standard'); setDesc('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>New deck</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-sm font-medium text-foreground">Name</label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Boros Energy"
              required
              autoFocus
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-sm font-medium text-foreground">Format</label>
            <Select value={format} onValueChange={setFormat}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {FORMATS.map((f) => (
                  <SelectItem key={f} value={f} className="capitalize">{f}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <label className="text-sm font-medium text-foreground">Description <span className="text-muted-foreground font-normal">(optional)</span></label>
            <Input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Brief description" />
          </div>
          {error && <p className="text-sm text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={loading || !name.trim()}>
              {loading ? 'Creating…' : 'Create deck'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

/* ── Import dialog ────────────────────────────────────────────────────────── */
function ImportDialog({ open, onClose, onImported }) {
  const [name, setName]         = useState('')
  const [format, setFormat]     = useState('standard')
  const [desc, setDesc]         = useState('')
  const [decklist, setDecklist] = useState('')
  const [result, setResult]     = useState(null)
  const [error, setError]       = useState('')
  const [loading, setLoading]   = useState(false)

  function handleClose() {
    setResult(null); setName(''); setFormat('standard')
    setDesc(''); setDecklist(''); setError('')
    onClose()
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError(''); setResult(null); setLoading(true)
    try {
      const res = await importDeck({ name, format, description: desc || null, decklist })
      setResult(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={(v) => !v && handleClose()}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>Import deck</DialogTitle>
        </DialogHeader>

        {result ? (
          <div className="space-y-3">
            <p className="text-sm text-foreground">
              Imported <strong>{result.resolved}</strong> cards into <strong className="text-primary">{result.deck.name}</strong>.
            </p>
            {result.unresolved.length > 0 && (
              <div className="rounded-md border border-destructive/30 bg-destructive/5 p-3">
                <p className="text-xs font-medium text-destructive mb-2">
                  Could not resolve ({result.unresolved.length}):
                </p>
                <ul className="text-xs text-muted-foreground space-y-0.5">
                  {result.unresolved.map((n) => <li key={n}>{n}</li>)}
                </ul>
              </div>
            )}
            {result.warnings.map((w, i) => (
              <p key={i} className="text-xs text-amber-400">{w}</p>
            ))}
            <DialogFooter>
              <Button onClick={() => { onImported(result.deck); handleClose() }}>Done</Button>
            </DialogFooter>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Name</label>
                <Input value={name} onChange={(e) => setName(e.target.value)} required autoFocus placeholder="Deck name" />
              </div>
              <div className="space-y-1.5">
                <label className="text-sm font-medium">Format</label>
                <Select value={format} onValueChange={setFormat}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {FORMATS.map((f) => <SelectItem key={f} value={f} className="capitalize">{f}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Decklist</label>
              <Textarea
                value={decklist}
                onChange={(e) => setDecklist(e.target.value)}
                rows={10}
                placeholder={'4 Lightning Bolt\n4 Goblin Guide\n2 Inspiring Vantage\n...\n\n(blank line separates sideboard)'}
                required
              />
            </div>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={handleClose}>Cancel</Button>
              <Button type="submit" disabled={loading || !name.trim() || !decklist.trim()}>
                {loading ? 'Importing…' : 'Import'}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}

/* ── Main component ──────────────────────────────────────────────────────── */
export default function DeckList({ decks, loading, error, onSelect, onDeckCreated, onDeckImported, onDeckDeleted }) {
  const [modal, setModal] = useState(null) // 'create' | 'import' | null

  async function handleDelete(id) {
    if (!confirm('Delete this deck?')) return
    await deleteDeck(id).catch(() => {})
    onDeckDeleted(id)
  }

  return (
    <div className="flex-1 overflow-auto p-4 md:p-6">
      <div className="mx-auto max-w-3xl">
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-display font-semibold text-foreground">My Decks</h1>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => setModal('import')}>
              <Upload className="h-4 w-4" />
              <span className="hidden sm:inline">Import</span>
            </Button>
            <Button size="sm" onClick={() => setModal('create')}>
              <Plus className="h-4 w-4" />
              <span className="hidden sm:inline">New deck</span>
            </Button>
          </div>
        </div>

        {loading && (
          <div className="flex justify-center py-12">
            <div className="h-6 w-6 rounded-full border-2 border-primary border-t-transparent animate-spin" />
          </div>
        )}
        {error && <p className="text-sm text-destructive py-4">{error}</p>}

        {!loading && decks.length === 0 && (
          <div className="flex flex-col items-center justify-center py-16 gap-3">
            <p className="text-muted-foreground text-sm">No decks yet.</p>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => setModal('import')}>Import a list</Button>
              <Button size="sm" onClick={() => setModal('create')}>Create one</Button>
            </div>
          </div>
        )}

        <div className="space-y-2">
          <AnimatePresence initial={false}>
            {decks.map((deck) => (
              <DeckRow
                key={deck.id}
                deck={deck}
                onSelect={onSelect}
                onDelete={handleDelete}
              />
            ))}
          </AnimatePresence>
        </div>
      </div>

      <CreateDialog
        open={modal === 'create'}
        onClose={() => setModal(null)}
        onCreated={(deck) => { onDeckCreated(deck); setModal(null) }}
      />
      <ImportDialog
        open={modal === 'import'}
        onClose={() => setModal(null)}
        onImported={(deck) => { onDeckImported(deck); setModal(null) }}
      />
    </div>
  )
}
