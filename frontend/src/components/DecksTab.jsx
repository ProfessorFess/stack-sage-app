import { useEffect, useState } from 'react';
import { createDeck, deleteDeck, importDeck, listDecks } from '../api/decks.js';
import DeckDetail from './DeckDetail.jsx';

const FORMATS = ['standard', 'pioneer', 'modern', 'legacy', 'vintage', 'commander', 'pauper'];

export default function DecksTab() {
  const [decks, setDecks]           = useState([]);
  const [loading, setLoading]       = useState(true);
  const [error, setError]           = useState('');
  const [selectedId, setSelectedId] = useState(null);

  // Modal state — 'create' | 'import' | null
  const [modal, setModal] = useState(null);

  useEffect(() => { load(); }, []);

  async function load() {
    setLoading(true);
    try {
      setDecks(await listDecks());
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete(e, id) {
    e.stopPropagation();
    if (!confirm('Delete this deck?')) return;
    await deleteDeck(id).catch(() => {});
    setDecks((prev) => prev.filter((d) => d.id !== id));
    if (selectedId === id) setSelectedId(null);
  }

  if (selectedId) {
    return (
      <DeckDetail
        deckId={selectedId}
        onBack={() => setSelectedId(null)}
      />
    );
  }

  return (
    <div className="decks-tab">
      <div className="decks-header">
        <h2>My Decks</h2>
        <div>
          <button className="btn-primary" onClick={() => setModal('create')}>+ New deck</button>
          <button className="btn-secondary" onClick={() => setModal('import')}>Import</button>
        </div>
      </div>

      {loading && <p className="loading">Loading decks…</p>}
      {error   && <p className="error">{error}</p>}

      {!loading && decks.length === 0 && (
        <p className="empty-hint">No decks yet. Create one or import a list.</p>
      )}

      <table className="deck-table">
        <tbody>
          {decks.map((d) => (
            <tr key={d.id} className="deck-row" onClick={() => setSelectedId(d.id)}>
              <td className="deck-name">{d.name}</td>
              <td className="deck-format">{d.format}</td>
              <td className="deck-count">{d.card_count} cards</td>
              <td>
                <button
                  className="icon-btn danger"
                  title="Delete"
                  onClick={(e) => handleDelete(e, d.id)}
                >
                  ✕
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {modal === 'create' && (
        <CreateModal
          onClose={() => setModal(null)}
          onCreated={(deck) => { setDecks((p) => [deck, ...p]); setModal(null); }}
        />
      )}
      {modal === 'import' && (
        <ImportModal
          onClose={() => setModal(null)}
          onImported={(deck) => { setDecks((p) => [deck, ...p]); setModal(null); }}
        />
      )}
    </div>
  );
}

/* ── Create deck modal ──────────────────────────────────────────────────────── */
function CreateModal({ onClose, onCreated }) {
  const [name, setName]         = useState('');
  const [format, setFormat]     = useState('standard');
  const [desc, setDesc]         = useState('');
  const [error, setError]       = useState('');
  const [loading, setLoading]   = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const deck = await createDeck({ name, format, description: desc || null });
      onCreated(deck);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Modal title="New deck" onClose={onClose}>
      <form onSubmit={handleSubmit}>
        <label>
          Name
          <input value={name} onChange={(e) => setName(e.target.value)} required autoFocus />
        </label>
        <label>
          Format
          <select value={format} onChange={(e) => setFormat(e.target.value)}>
            {FORMATS.map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
        </label>
        <label>
          Description (optional)
          <input value={desc} onChange={(e) => setDesc(e.target.value)} />
        </label>
        {error && <p className="error">{error}</p>}
        <div className="modal-actions">
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? 'Creating…' : 'Create'}
          </button>
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </Modal>
  );
}

/* ── Import deck modal ──────────────────────────────────────────────────────── */
function ImportModal({ onClose, onImported }) {
  const [name, setName]         = useState('');
  const [format, setFormat]     = useState('standard');
  const [desc, setDesc]         = useState('');
  const [decklist, setDecklist] = useState('');
  const [result, setResult]     = useState(null);
  const [error, setError]       = useState('');
  const [loading, setLoading]   = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setResult(null);
    setLoading(true);
    try {
      const res = await importDeck({ name, format, description: desc || null, decklist });
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  if (result) {
    return (
      <Modal title="Import complete" onClose={onClose}>
        <p>Imported <strong>{result.resolved}</strong> cards into <strong>{result.deck.name}</strong>.</p>
        {result.unresolved.length > 0 && (
          <>
            <p className="error">Could not resolve ({result.unresolved.length}):</p>
            <ul className="unresolved-list">
              {result.unresolved.map((n) => <li key={n}>{n}</li>)}
            </ul>
          </>
        )}
        {result.warnings.map((w, i) => <p key={i} className="warn">{w}</p>)}
        <div className="modal-actions">
          <button className="btn-primary" onClick={() => onImported(result.deck)}>Done</button>
        </div>
      </Modal>
    );
  }

  return (
    <Modal title="Import deck" onClose={onClose}>
      <form onSubmit={handleSubmit}>
        <label>
          Deck name
          <input value={name} onChange={(e) => setName(e.target.value)} required autoFocus />
        </label>
        <label>
          Format
          <select value={format} onChange={(e) => setFormat(e.target.value)}>
            {FORMATS.map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
        </label>
        <label>
          Description (optional)
          <input value={desc} onChange={(e) => setDesc(e.target.value)} />
        </label>
        <label>
          Decklist
          <textarea
            value={decklist}
            onChange={(e) => setDecklist(e.target.value)}
            rows={12}
            placeholder={'4 Lightning Bolt\n4 Goblin Guide\n...\n\n(blank line separates sideboard)'}
            required
          />
        </label>
        {error && <p className="error">{error}</p>}
        <div className="modal-actions">
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? 'Importing…' : 'Import'}
          </button>
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </Modal>
  );
}

/* ── Simple modal wrapper ───────────────────────────────────────────────────── */
function Modal({ title, onClose, children }) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{title}</h3>
          <button className="icon-btn" onClick={onClose}>✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}
