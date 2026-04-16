import { NavLink, useNavigate } from 'react-router-dom'
import { MessageSquare, Library, Search, LogOut } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

const NAV_ITEMS = [
  { to: '/chat',  label: 'Chat',        icon: MessageSquare },
  { to: '/decks', label: 'Decks',       icon: Library },
  { to: '/cards', label: 'Card Search', icon: Search },
]

const SKILL_VARIANT = {
  new:         'secondary',
  casual:      'accent',
  competitive: 'default',
}

export default function Topbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  function handleLogout() {
    logout()
    navigate('/login')
  }

  return (
    <header className="sticky top-0 z-40 flex h-14 items-center gap-4 border-b border-border bg-background/95 backdrop-blur px-4 md:px-6">
      {/* Brand */}
      <div className="flex items-center gap-2 mr-4">
        <span className="text-lg font-display font-semibold text-primary tracking-wide">
          Stack Sage
        </span>
      </div>

      {/* Navigation */}
      <nav className="flex items-center gap-1 flex-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-secondary text-foreground'
                  : 'text-muted-foreground hover:bg-secondary/60 hover:text-foreground'
              )
            }
          >
            <Icon className="h-4 w-4" />
            <span className="hidden sm:inline">{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* User */}
      {user && (
        <div className="flex items-center gap-3">
          <span className="hidden md:block text-xs text-muted-foreground truncate max-w-[160px]">
            {user.email}
          </span>
          <Badge variant={SKILL_VARIANT[user.skill_level] ?? 'secondary'} className="hidden sm:flex capitalize">
            {user.skill_level}
          </Badge>
          <Button variant="ghost" size="icon" onClick={handleLogout} title="Sign out">
            <LogOut className="h-4 w-4" />
          </Button>
        </div>
      )}
    </header>
  )
}
