import { useState } from 'react';
import { searchCards } from '../api/cards.js';

const FORMATS = ['', 'standard', 'pioneer', 'modern', 'legacy', 'vintage', 'commander', 'pauper'];

const COLOR_SYMBOLS = { W: '☀', U: '💧', B: '💀', R: '🔥', G: '🌿' };

export default function CardSearchTab() {
  const [query, setQuery]     = useState('');
  const [format, setFormat]   = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError]     = useState('');
  const [searched, setSearched] = useState(false);

  async function handleSearch(e) {
    e.preventDefault();
    if (!query.trim()) return;
    setError('');
    setLoading(true);
    setSearched(true);
    try {
      setResults(await searchCards(query.trim(), format || null));
    } catch (err) {
      setError(err.message);
      setResults([]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="card-search-tab">
      <form className="search-bar" onSubmit={handleSearch}>
        <input
          className="search-input"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Scryfall query — e.g. lightning bolt, t:creature cmc=1, o:flying"
          autoFocus
        />
        <select value={format} onChange={(e) => setFormat(e.target.value)}>
          {FORMATS.map((f) => (
            <option key={f} value={f}>{f || 'Any format'}</option>
          ))}
        </select>
        <button className="btn-primary" type="submit" disabled={loading || !query.trim()}>
          {loading ? 'Searching…' : 'Search'}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {searched && !loading && results.length === 0 && !error && (
        <p className="empty-hint">No cards found.</p>
      )}

      <div className="card-grid">
        {results.map((card) => (
          <div key={card.scryfall_id} className="card-result">
            {card.image_uri ? (
              <img
                src={card.image_uri}
                alt={card.name}
                className="card-image"
                loading="lazy"
              />
            ) : (
              <div className="card-image-placeholder">{card.name}</div>
            )}
            <div className="card-info">
              <div className="card-name-row">
                <strong>{card.name}</strong>
                <span className="card-mana">{card.mana_cost || ''}</span>
              </div>
              {card.type_line && (
                <p className="card-type">{card.type_line}</p>
              )}
              {card.oracle_text && (
                <p className="card-oracle">{card.oracle_text}</p>
              )}
              {card.cmc != null && (
                <p className="card-cmc">CMC: {card.cmc}</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
