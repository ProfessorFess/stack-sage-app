import { apiJson } from './client.js';

export const searchCards = (q, format = null) => {
  const params = new URLSearchParams({ q });
  if (format) params.set('format', format);
  return apiJson(`/cards/search?${params}`);
};
