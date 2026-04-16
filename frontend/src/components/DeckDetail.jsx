import { useEffect, useState } from 'react';
import { getDeck } from '../api/decks.js';

export default function DeckDetail({ deckId, onBack }) {
  const [deck, setDeck]     = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError]   = useState('');

  useEffect(() => {
    setLoading(true);
    getDeck(deckId)
      .then(setDeck)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [deckId]);

  if (loading) return <p className="loading">Loading deck…</p>;
  if (error)   return <p className="error">{error}</p>;
  if (!deck)   return null;

  const main      = deck.cards.filter((c) => c.board === 'main');
  const side      = deck.cards.filter((c) => c.board === 'sideboard');
  const commander = deck.cards.filter((c) => c.board === 'commander');

  return (
    <div className="deck-detail">
      <button className="link-btn" onClick={onBack}>← Back</button>
      <h2>{deck.name}</h2>
      <p className="deck-meta">
        Format: <strong>{deck.format}</strong> &nbsp;|&nbsp; {deck.card_count} cards
        {deck.description && <> &nbsp;|&nbsp; {deck.description}</>}
      </p>

      {commander.length > 0 && (
        <BoardSection title="Commander" cards={commander} />
      )}
      <BoardSection title={`Main deck (${main.length})`} cards={main} />
      {side.length > 0 && (
        <BoardSection title={`Sideboard (${side.length})`} cards={side} />
      )}
    </div>
  );
}

function BoardSection({ title, cards }) {
  // Sort by name for easy scanning
  const sorted = [...cards].sort((a, b) => a.card_name.localeCompare(b.card_name));
  return (
    <div className="board-section">
      <h3>{title}</h3>
      <table className="card-table">
        <thead>
          <tr><th>Qty</th><th>Card</th></tr>
        </thead>
        <tbody>
          {sorted.map((c) => (
            <tr key={c.id}>
              <td className="qty">{c.quantity}</td>
              <td>{c.card_name}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
