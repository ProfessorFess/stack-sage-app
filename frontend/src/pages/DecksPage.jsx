import { useEffect, useState } from 'react'
import { listDecks } from '@/api/decks'
import DeckList from '@/components/decks/DeckList'
import DeckDetail from '@/components/decks/DeckDetail'

export default function DecksPage() {
  const [decks, setDecks]         = useState([])
  const [loading, setLoading]     = useState(true)
  const [error, setError]         = useState('')
  const [selectedId, setSelectedId] = useState(null)

  useEffect(() => {
    load()
  }, [])

  async function load() {
    setLoading(true)
    try {
      setDecks(await listDecks())
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  if (selectedId) {
    return (
      <DeckDetail
        deckId={selectedId}
        onBack={() => setSelectedId(null)}
      />
    )
  }

  return (
    <DeckList
      decks={decks}
      loading={loading}
      error={error}
      onSelect={setSelectedId}
      onDeckCreated={(deck) => setDecks((prev) => [deck, ...prev])}
      onDeckImported={(deck) => setDecks((prev) => [deck, ...prev])}
      onDeckDeleted={(id) => setDecks((prev) => prev.filter((d) => d.id !== id))}
    />
  )
}
