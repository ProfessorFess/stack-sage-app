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
