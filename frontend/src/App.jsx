import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { useAuth } from '@/context/AuthContext'
import AppShell from '@/components/layout/AppShell'
import ChatPage from '@/pages/ChatPage'
import JudgePage from '@/pages/JudgePage'
import DecksPage from '@/pages/DecksPage'
import CardSearchPage from '@/pages/CardSearchPage'
import LoginPage from '@/pages/LoginPage'
import RegisterPage from '@/pages/RegisterPage'

const pageVariants = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.2, ease: 'easeOut' } },
  exit:    { opacity: 0, y: -6, transition: { duration: 0.15, ease: 'easeIn' } },
}

function PageMotion({ children }) {
  return (
    <motion.div
      variants={pageVariants}
      initial="initial"
      animate="animate"
      exit="exit"
      className="flex flex-1 flex-col overflow-hidden"
    >
      {children}
    </motion.div>
  )
}

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <LoadingScreen />
  if (!user) return <Navigate to="/login" replace />
  return children
}

function LoadingScreen() {
  return (
    <div className="flex h-screen items-center justify-center bg-background">
      <div className="flex flex-col items-center gap-4">
        <div className="h-8 w-8 rounded-full border-2 border-primary border-t-transparent animate-spin" />
        <p className="text-sm text-muted-foreground">Loading…</p>
      </div>
    </div>
  )
}

function AnimatedRoutes() {
  const location = useLocation()
  const { user, loading } = useAuth()

  if (loading) return <LoadingScreen />

  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={location.pathname}>
        <Route
          path="/login"
          element={
            user ? <Navigate to="/judge" replace /> : (
              <PageMotion><LoginPage /></PageMotion>
            )
          }
        />
        <Route
          path="/register"
          element={
            user ? <Navigate to="/judge" replace /> : (
              <PageMotion><RegisterPage /></PageMotion>
            )
          }
        />

        <Route
          element={
            <ProtectedRoute>
              <AppShell />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="/judge" replace />} />
          <Route path="/judge" element={<PageMotion><JudgePage /></PageMotion>} />
          <Route path="/chat" element={<Navigate to="/judge" replace />} />
          <Route path="/assistant" element={<PageMotion><ChatPage /></PageMotion>} />
          <Route path="/decks" element={<PageMotion><DecksPage /></PageMotion>} />
          <Route path="/cards" element={<PageMotion><CardSearchPage /></PageMotion>} />
        </Route>

        <Route path="*" element={<Navigate to="/judge" replace />} />
      </Routes>
    </AnimatePresence>
  )
}

export default function App() {
  return <AnimatedRoutes />
}
