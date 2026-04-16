import { apiJson, apiFetch } from './client.js';

export const listDecks = () => apiJson('/decks');
export const getDeck   = (id) => apiJson(`/decks/${id}`);
export const createDeck = (body) =>
  apiJson('/decks', { method: 'POST', body: JSON.stringify(body) });
export const updateDeck = (id, body) =>
  apiJson(`/decks/${id}`, { method: 'PATCH', body: JSON.stringify(body) });
export const deleteDeck = (id) =>
  apiFetch(`/decks/${id}`, { method: 'DELETE' });
export const importDeck = (body) =>
  apiJson('/decks/import', { method: 'POST', body: JSON.stringify(body) });

// ── Card mutations (return updated DeckDetailResponse) ────────────────────────
export const addCardToDeck = (deckId, body) =>
  apiJson(`/decks/${deckId}/cards`, { method: 'POST', body: JSON.stringify(body) });

export const updateDeckCard = (deckId, cardId, body) =>
  apiJson(`/decks/${deckId}/cards/${cardId}`, { method: 'PATCH', body: JSON.stringify(body) });

export const removeDeckCard = (deckId, cardId) =>
  apiJson(`/decks/${deckId}/cards/${cardId}`, { method: 'DELETE' });
