import { NavLink, useNavigate } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { cn } from '@/lib/utils'

// Deck building and the general assistant (meta, deck advice) are parked while the
// judge is the focus. Set VITE_SHOW_EXTRAS=true to bring their tabs back.
const SHOW_EXTRAS = import.meta.env.VITE_SHOW_EXTRAS === 'true'

const NAV_ITEMS = [
  { to: '/judge', label: 'Judge' },
  { to: '/cards', label: 'Card search' },
  ...(SHOW_EXTRAS
    ? [
        { to: '/decks', label: 'Decks' },
        { to: '/assistant', label: 'Assistant' },
      ]
    : []),
]

export default function Topbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  function handleLogout() {
    logout()
    navigate('/login')
  }

  return (
    <header className="sticky top-0 z-40 flex h-12 items-stretch border-b border-border bg-background/95 backdrop-blur">
      <NavLink
        to="/judge"
        className="flex items-center px-5 font-display text-[1.15rem] font-semibold text-foreground"
        aria-label="Stack Sage home"
      >
        Stack Sage
      </NavLink>

      <nav className="flex flex-1 items-stretch" aria-label="Main">
        {NAV_ITEMS.map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'relative flex items-center px-3 text-sm transition-colors sm:px-4',
                isActive
                  ? 'text-foreground after:absolute after:inset-x-3 after:bottom-0 after:h-0.5 after:rounded-full after:bg-primary sm:after:inset-x-4'
                  : 'text-muted-foreground hover:text-foreground',
              )
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>

      {user && (
        <div className="flex items-center gap-3 px-4">
          <span className="hidden max-w-[180px] truncate text-xs text-muted-foreground md:block">{user.email}</span>
          <button
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
            className="flex h-8 w-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      )}
    </header>
  )
}
