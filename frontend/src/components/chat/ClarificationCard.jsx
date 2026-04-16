import { motion } from 'framer-motion'

export default function ClarificationCard({ question }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="log-clari"
      style={{ marginLeft: '1rem' }}
    >
      <p
        style={{
          fontFamily: '"JetBrains Mono", monospace',
          fontSize: '9px',
          letterSpacing: '0.14em',
          color: 'hsl(var(--accent))',
          marginBottom: '0.5rem',
          textTransform: 'uppercase',
        }}
      >
        ◆ Clarification Required
      </p>
      <p className="text-sm text-foreground/90 leading-relaxed">{question}</p>
    </motion.div>
  )
}
