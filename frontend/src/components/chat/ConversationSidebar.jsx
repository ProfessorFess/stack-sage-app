import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Trash2 } from 'lucide-react'
import { ScrollArea } from '@/components/ui/scroll-area'
import { cn } from '@/lib/utils'

export default function ConversationSidebar({ conversations, activeId, onNew, onSelect, onDelete }) {
  return (
    <aside className="sidebar-glass flex w-56 shrink-0 flex-col">
      {/* Header */}
      <div className="px-4 pt-4 pb-3 border-b border-border/40">
        <p className="ui-label mb-3">Consultations</p>
        <button
          onClick={onNew}
          className="btn-tap w-full flex items-center gap-2 px-3 py-1.5 text-left border border-primary/25 bg-primary/5 hover:bg-primary/10 hover:border-primary/40 transition-colors"
          style={{ borderRadius: '2px' }}
        >
          <Plus className="h-3 w-3 text-primary shrink-0" />
          <span
            style={{
              fontFamily: '"JetBrains Mono", monospace',
              fontSize: '11px',
              letterSpacing: '0.08em',
              color: 'hsl(var(--primary))',
            }}
          >
            NEW SESSION
          </span>
        </button>
      </div>

      {/* Conversation list */}
      <ScrollArea className="flex-1">
        <div className="py-2">
          <AnimatePresence initial={false}>
            {conversations.length === 0 ? (
              <p className="px-4 py-6 text-[10px] font-mono text-muted-foreground tracking-wider uppercase">
                No sessions yet
              </p>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.id === activeId
                return (
                  <motion.div
                    key={conv.id}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: -10 }}
                    transition={{ duration: 0.14 }}
                  >
                    <button
                      className={cn(
                        'group relative w-full flex items-start gap-0 text-left transition-colors',
                        isActive
                          ? 'bg-secondary/40 text-foreground'
                          : 'text-muted-foreground hover:bg-secondary/20 hover:text-foreground/80'
                      )}
                      onClick={() => onSelect(conv)}
                    >
                      {/* Gold tick for active */}
                      <span
                        className="shrink-0 self-stretch"
                        style={{
                          width: '3px',
                          background: isActive ? 'hsl(var(--primary))' : 'transparent',
                          transition: 'background 0.15s ease',
                        }}
                      />

                      <span className="flex-1 flex flex-col gap-0.5 px-3 py-2.5">
                        <span
                          className="truncate leading-snug"
                          style={{ fontSize: '12px', fontWeight: isActive ? 500 : 400 }}
                        >
                          {conv.title || 'Untitled'}
                        </span>
                        {conv.updated_at && (
                          <span
                            style={{
                              fontFamily: '"JetBrains Mono", monospace',
                              fontSize: '9px',
                              letterSpacing: '0.06em',
                              color: 'hsl(var(--muted-foreground))',
                              opacity: 0.7,
                            }}
                          >
                            {new Date(conv.updated_at).toLocaleDateString('en-US', {
                              month: 'short',
                              day: 'numeric',
                            })}
                          </span>
                        )}
                      </span>

                      {/* Delete */}
                      <button
                        className="shrink-0 self-start mt-2.5 mr-2 p-0.5 opacity-0 group-hover:opacity-100 hover:text-destructive transition-all"
                        title="Delete session"
                        onClick={(e) => { e.stopPropagation(); onDelete(conv.id) }}
                      >
                        <Trash2 className="h-2.5 w-2.5" />
                      </button>
                    </button>
                  </motion.div>
                )
              })
            )}
          </AnimatePresence>
        </div>
      </ScrollArea>

      {/* Footer rule */}
      <div
        className="px-4 py-3 border-t border-border/40"
        style={{ borderTop: '1px solid hsl(var(--primary) / 0.08)' }}
      >
        <p className="ui-label opacity-40">Stack Sage v0.1</p>
      </div>
    </aside>
  )
}
