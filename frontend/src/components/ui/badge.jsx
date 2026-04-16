import { cva } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium transition-colors',
  {
    variants: {
      variant: {
        default:
          'border-transparent bg-primary/20 text-primary',
        secondary:
          'border-transparent bg-secondary text-secondary-foreground',
        destructive:
          'border-transparent bg-destructive/20 text-destructive',
        outline:
          'border-border text-foreground',
        accent:
          'border-transparent bg-accent/20 text-accent',
        // Agent-specific
        'card-search':  'border-blue-500/30 bg-blue-500/10 text-blue-400',
        'rules-judge':  'border-purple-500/30 bg-purple-500/10 text-purple-400',
        'meta-analysis':'border-amber-500/30 bg-amber-500/10 text-amber-400',
        'deck-builder': 'border-green-500/30 bg-green-500/10 text-green-400',
        // Format
        standard:  'border-sky-500/30 bg-sky-500/10 text-sky-400',
        pioneer:   'border-violet-500/30 bg-violet-500/10 text-violet-400',
        modern:    'border-orange-500/30 bg-orange-500/10 text-orange-400',
        legacy:    'border-amber-500/30 bg-amber-500/10 text-amber-400',
        vintage:   'border-yellow-500/30 bg-yellow-500/10 text-yellow-400',
        commander: 'border-green-500/30 bg-green-500/10 text-green-400',
        pauper:    'border-gray-500/30 bg-gray-500/10 text-gray-400',
      },
    },
    defaultVariants: { variant: 'default' },
  }
)

function Badge({ className, variant, ...props }) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
