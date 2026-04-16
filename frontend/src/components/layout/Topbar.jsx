import { NavLink, useNavigate } from 'react-router-dom'
import { MessageSquare, Library, Search, LogOut } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { cn } from '@/lib/utils'

const NAV_ITEMS = [
  { to: '/chat',  label: 'JUDGE LOG',   icon: MessageSquare },
  { to: '/decks', label: 'GRIMOIRE',    icon: Library },
  { to: '/cards', label: 'ORACLE',      icon: Search },
]

const SKILL_COLOR = {
  new:         'hsl(var(--muted-foreground))',
  casual:      'hsl(var(--accent))',
  competitive: 'hsl(var(--primary))',
}

export default function Topbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  function handleLogout() {
    logout()
    navigate('/login')
  }

  return (
    <header
      className="sticky top-0 z-40 flex h-12 items-stretch gap-0 bg-background/96 backdrop-blur"
      style={{ borderBottom: '1px solid hsl(var(--primary) / 0.12)' }}
    >
      {/* Brand — left-heavy, no centering */}
      <div
        className="flex items-center px-5 shrink-0"
        style={{ borderRight: '1px solid hsl(var(--border) / 0.4)' }}
      >
        <span
          className="font-display font-semibold tracking-[0.08em]"
          style={{
            fontSize: '15px',
            color: 'hsl(var(--primary))',
            textShadow: '0 0 18px hsl(var(--primary) / 0.3)',
          }}
        >
          STACK SAGE
        </span>
      </div>

      {/* Navigation — flush left */}
      <nav className="flex items-stretch flex-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'relative flex items-center gap-2 px-4 transition-colors',
                isActive ? 'text-foreground' : 'text-muted-foreground hover:text-foreground/70'
              )
            }
          >
            {({ isActive }) => (
              <>
                {/* Bottom indicator bar */}
                {isActive && (
                  <span
                    style={{
                      position: 'absolute',
                      bottom: 0,
                      left: 0,
                      right: 0,
                      height: '2px',
                      background: 'hsl(var(--primary))',
                      boxShadow: '0 0 6px hsl(var(--primary) / 0.5)',
                    }}
                  />
                )}
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span
                  style={{
                    fontFamily: '"JetBrains Mono", monospace',
                    fontSize: '10px',
                    letterSpacing: '0.12em',
                    fontWeight: 500,
                  }}
                  className="hidden sm:inline"
                >
                  {label}
                </span>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* User — right side */}
      {user && (
        <div
          className="flex items-center gap-3 px-4 shrink-0"
          style={{ borderLeft: '1px solid hsl(var(--border) / 0.4)' }}
        >
          <span
            className="hidden md:block truncate max-w-[140px]"
            style={{
              fontFamily: '"JetBrains Mono", monospace',
              fontSize: '10px',
              letterSpacing: '0.06em',
              color: 'hsl(var(--muted-foreground))',
            }}
          >
            {user.email}
          </span>

          {user.skill_level && (
            <span
              className="hidden sm:inline"
              style={{
                fontFamily: '"JetBrains Mono", monospace',
                fontSize: '9px',
                letterSpacing: '0.14em',
                textTransform: 'uppercase',
                color: SKILL_COLOR[user.skill_level] ?? 'hsl(var(--muted-foreground))',
                border: `1px solid ${SKILL_COLOR[user.skill_level] ?? 'hsl(var(--border))'}`,
                padding: '2px 6px',
                borderRadius: '1px',
                opacity: 0.85,
              }}
            >
              {user.skill_level}
            </span>
          )}

          <button
            onClick={handleLogout}
            title="Sign out"
            className="btn-tap flex items-center justify-center text-muted-foreground hover:text-foreground transition-colors"
            style={{ width: '28px', height: '28px' }}
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </header>
  )
}
