import { Outlet } from 'react-router-dom'
import Topbar from './Topbar'
import { TooltipProvider } from '@/components/ui/tooltip'

export default function AppShell() {
  return (
    <TooltipProvider>
      <div className="flex min-h-screen flex-col bg-background">
        <Topbar />
        <main className="flex flex-1 flex-col overflow-hidden">
          <Outlet />
        </main>
      </div>
    </TooltipProvider>
  )
}
