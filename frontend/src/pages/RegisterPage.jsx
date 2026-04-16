import { useState } from 'react';
import { getMe, register } from '../api/auth.js';
import { login } from '../api/auth.js';
import { setToken } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';

export default function RegisterPage({ onSwitch }) {
  const { loginSuccess } = useAuth();
  const [email, setEmail]       = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm]   = useState('');
  const [error, setError]       = useState('');
  const [loading, setLoading]   = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (password !== confirm) {
      setError('Passwords do not match');
      return;
    }
    setError('');
    setLoading(true);
    try {
      await register(email, password);
      // Auto-login after registration
      const { access_token } = await login(email, password);
      setToken(access_token);
      const me = await getMe();
      loginSuccess(access_token, me);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1>Stack Sage</h1>
        <h2>Create account</h2>
        <form onSubmit={handleSubmit}>
          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoFocus
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          <label>
            Confirm password
            <input
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              required
            />
          </label>
          {error && <p className="error">{error}</p>}
          <button type="submit" disabled={loading}>
            {loading ? 'Creating account…' : 'Register'}
          </button>
        </form>
        <p className="switch-link">
          Already have an account?{' '}
          <button className="link-btn" onClick={onSwitch}>
            Sign in
          </button>
        </p>
      </div>
    </div>
  );
}
