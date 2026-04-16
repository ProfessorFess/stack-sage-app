import { HelpCircle } from 'lucide-react'
import { motion } from 'framer-motion'

export default function ClarificationCard({ question }) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.97 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.2 }}
      className="flex gap-3 rounded-lg border border-accent/30 bg-accent/5 px-4 py-3"
    >
      <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
      <div>
        <p className="text-xs font-medium text-accent mb-1">Clarification needed</p>
        <p className="text-sm text-foreground/90">{question}</p>
      </div>
    </motion.div>
  )
}
