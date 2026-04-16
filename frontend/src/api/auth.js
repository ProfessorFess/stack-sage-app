import { apiJson } from './client.js';

export async function login(email, password) {
  // OAuth2PasswordRequestForm expects form-encoded body
  const body = new URLSearchParams({ username: email, password });
  const res = await fetch('/auth/token', { method: 'POST', body });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Login failed');
  }
  return res.json(); // { access_token, token_type }
}

export const register = (email, password) =>
  apiJson('/users/register', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });

export const getMe = () => apiJson('/users/me');
