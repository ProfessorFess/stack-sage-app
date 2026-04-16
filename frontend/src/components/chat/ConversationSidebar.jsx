import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Trash2, MessageSquare } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { cn } from '@/lib/utils'

export default function ConversationSidebar({ conversations, activeId, onNew, onSelect, onDelete }) {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-border bg-card/30">
      <div className="p-3 border-b border-border">
        <Button onClick={onNew} className="w-full" size="sm">
          <Plus className="h-4 w-4" />
          New chat
        </Button>
      </div>

      <ScrollArea className="flex-1">
        <div className="p-2 space-y-0.5">
          <AnimatePresence initial={false}>
            {conversations.length === 0 ? (
              <p className="px-2 py-4 text-xs text-center text-muted-foreground">
                No conversations yet
              </p>
            ) : (
              conversations.map((conv) => (
                <motion.div
                  key={conv.id}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -8 }}
                  transition={{ duration: 0.15 }}
                >
                  <button
                    className={cn(
                      'group flex w-full items-center gap-2 rounded-md px-2 py-2 text-left text-sm transition-colors',
                      conv.id === activeId
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:bg-secondary/50 hover:text-foreground'
                    )}
                    onClick={() => onSelect(conv)}
                  >
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-60" />
                    <span className="flex-1 truncate">
                      {conv.title || 'Untitled'}
                    </span>
                    <button
                      className="shrink-0 rounded p-0.5 opacity-0 group-hover:opacity-100 hover:bg-destructive/20 hover:text-destructive transition-all"
                      title="Delete"
                      onClick={(e) => { e.stopPropagation(); onDelete(conv.id) }}
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </button>
                </motion.div>
              ))
            )}
          </AnimatePresence>
        </div>
      </ScrollArea>
    </aside>
  )
}
