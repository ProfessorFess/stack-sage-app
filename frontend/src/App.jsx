import { useState } from 'react';
import CardSearchTab from './components/CardSearchTab.jsx';
import ChatTab from './components/ChatTab.jsx';
import DecksTab from './components/DecksTab.jsx';
import { useAuth } from './context/AuthContext.jsx';
import LoginPage from './pages/LoginPage.jsx';
import RegisterPage from './pages/RegisterPage.jsx';

const TABS = ['Chat', 'Decks', 'Card Search'];

export default function App() {
  const { user, loading, logout } = useAuth();
  const [authPage, setAuthPage]   = useState('login'); // 'login' | 'register'
  const [activeTab, setActiveTab] = useState('Chat');

  if (loading) {
    return <div className="loading-screen">Loading…</div>;
  }

  if (!user) {
    return authPage === 'login'
      ? <LoginPage    onSwitch={() => setAuthPage('register')} />
      : <RegisterPage onSwitch={() => setAuthPage('login')} />;
  }

  return (
    <div className="app">
      <header className="topbar">
        <span className="app-title">Stack Sage</span>
        <nav className="tab-nav">
          {TABS.map((t) => (
            <button
              key={t}
              className={`tab-btn ${activeTab === t ? 'active' : ''}`}
              onClick={() => setActiveTab(t)}
            >
              {t}
            </button>
          ))}
        </nav>
        <div className="user-info">
          <span>{user.email}</span>
          <span className="skill-badge">{user.skill_level}</span>
          <button className="link-btn" onClick={logout}>Sign out</button>
        </div>
      </header>

      <main className="main-content">
        {activeTab === 'Chat'        && <ChatTab />}
        {activeTab === 'Decks'       && <DecksTab />}
        {activeTab === 'Card Search' && <CardSearchTab />}
      </main>
    </div>
  );
}
