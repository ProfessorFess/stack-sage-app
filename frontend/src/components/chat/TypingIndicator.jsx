import { motion } from 'framer-motion'

const DOT_VARIANTS = {
  animate: (i) => ({
    y: [0, -6, 0],
    transition: {
      duration: 0.7,
      repeat: Infinity,
      delay: i * 0.12,
      ease: 'easeInOut',
    },
  }),
}

export default function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 h-5 px-1">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          custom={i}
          variants={DOT_VARIANTS}
          animate="animate"
          className="block h-1.5 w-1.5 rounded-full bg-muted-foreground"
        />
      ))}
    </div>
  )
}
