import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { getRule, primeRule, reportRuling } from '@/api/judge'
import CardHoverPreview from '@/components/cards/CardHoverPreview'
import RichText from './RichText'

/** One ruling from the judge: verdict, the steps behind it, and the rules it rests on. */
export default function RulingCard({ ruling, onAsk }) {
  const [openRule, setOpenRule] = useState(null)
  const cards = ruling.cards || []
  const citations = ruling.citations || []

  useEffect(() => {
    citations.forEach(primeRule)
  }, [citations])

  if (ruling.needs_clarification) {
    return (
      <article className="ruling ruling--question" aria-label="The judge needs more information">
        <p className="ruling-lead">I need one more detail to rule on this.</p>
        <div className="verdict">
          <RichText text={ruling.clarifying_question || ruling.ruling} cards={cards} />
        </div>
        {ruling.card_options?.some((u) => u.options?.length) && onAsk && (
          <div className="card-options" role="group" aria-label="Choose the card you meant">
            {ruling.card_options.flatMap((u) =>
              (u.options || []).map((opt) => (
                <button key={`${u.query}-${opt}`} type="button" className="ghost-button" onClick={() => onAsk(`I meant ${opt}.`)}>
                  {opt}
                </button>
              )),
            )}
          </div>
        )}
        {ruling.ruling && ruling.clarifying_question && (
          <div className="explanation">
            <RichText text={ruling.ruling} cards={cards} onRule={setOpenRule} activeRule={openRule} />
          </div>
        )}
        {openRule && (
          <RulePanel
            number={openRule}
            quote={citations.find((c) => c.rule === openRule)?.quote}
            onClose={() => setOpenRule(null)}
          />
        )}
      </article>
    )
  }

  return (
    <article className="ruling" aria-label="Ruling">
      {ruling.scope && ruling.scope !== 'rules' && <p className="ruling-lead">Outside what I rule on</p>}
      <div className="verdict">
        <RichText text={ruling.ruling} cards={cards} onRule={setOpenRule} activeRule={openRule} />
      </div>

      {ruling.explanation && (
        <div className="explanation">
          <RichText text={ruling.explanation} cards={cards} onRule={setOpenRule} activeRule={openRule} />
        </div>
      )}

      {openRule && (
        <RulePanel
          number={openRule}
          quote={citations.find((c) => c.rule === openRule)?.quote}
          onClose={() => setOpenRule(null)}
        />
      )}

      {ruling.assumptions?.length > 0 && (
        <p className="assumptions">
          This assumes {ruling.assumptions.map((a) => a.replace(/\.$/, '')).join('; ')}.
        </p>
      )}

      {ruling.confidence && ruling.confidence !== 'high' && (
        <p className="confidence-note">
          This ruling depends on an interpretation the rules don't spell out. At a competitive event, confirm it with
          the floor judge.
        </p>
      )}

      {(citations.length > 0 || cards.length > 0) && (
        <div className="ruling-sources">
          {citations.length > 0 && (
            <div className="sources-block">
              <h3 className="sources-heading">Rules applied</h3>
              <ul className="cite-list">
                {citations.map((c) => (
                  <li key={c.rule}>
                    <button
                      type="button"
                      className={`rule-ref ${openRule === c.rule ? 'is-active' : ''}`}
                      onClick={() => setOpenRule(openRule === c.rule ? null : c.rule)}
                      aria-expanded={openRule === c.rule}
                    >
                      {c.rule}
                    </button>
                    <span className="cite-why">{c.why}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {cards.length > 0 && (
            <div className="sources-block">
              <h3 className="sources-heading">Cards</h3>
              <ul className="card-strip">
                {cards.map((c) => (
                  <li key={c.name}>
                    <CardHoverPreview imageUri={c.image} cardName={c.name} side="top">
                      <a
                        className="card-chip"
                        href={c.scryfall_uri || `https://scryfall.com/search?q=!"${encodeURIComponent(c.name)}"`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {c.image && <img src={c.image} alt="" loading="lazy" />}
                        <span>{c.name}</span>
                      </a>
                    </CardHoverPreview>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="ruling-foot">
        {ruling.meta?.timing_s && ruling.meta.rules_considered != null && (
          <p className="ruling-meta">
            Answered in {sum(ruling.meta.timing_s).toFixed(1)} s from {ruling.meta.rules_considered} rules and current
            Oracle text.
          </p>
        )}
        {ruling.message_id && <ReportRuling messageId={ruling.message_id} />}
      </div>
    </article>
  )
}

function ReportRuling({ messageId }) {
  const [state, setState] = useState('idle') // idle | open | sending | sent | error
  const [note, setNote] = useState('')

  async function send(e) {
    e.preventDefault()
    setState('sending')
    try {
      await reportRuling(messageId, note.trim())
      setState('sent')
    } catch {
      setState('error')
    }
  }

  if (state === 'sent') return <p className="report-done">Reported. Thanks, this helps fix the judge.</p>
  if (state === 'idle')
    return (
      <button type="button" className="report-link" onClick={() => setState('open')}>
        Report this ruling
      </button>
    )
  return (
    <form className="report-form" onSubmit={send}>
      <label htmlFor={`report-${messageId}`}>What looks wrong? (optional)</label>
      <textarea
        id={`report-${messageId}`}
        rows={2}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="For example: it should be 4 damage, not 3."
        autoFocus
      />
      <div className="report-actions">
        <button type="submit" className="ghost-button" disabled={state === 'sending'}>
          {state === 'sending' ? 'Sending…' : 'Send report'}
        </button>
        <button type="button" className="report-link" onClick={() => setState('idle')}>
          Cancel
        </button>
        {state === 'error' && <span className="report-error">Couldn't send the report. Try again.</span>}
      </div>
    </form>
  )
}

function sum(t) {
  return Object.values(t || {}).reduce((a, b) => a + (Number(b) || 0), 0)
}

// Highlight the part of the rule the ruling relies on (matching ignores curly quotes and case).
function Highlighted({ text, quote }) {
  if (!quote) return text
  const fold = (s) => s.replace(/[’‘]/g, "'").replace(/[“”]/g, '"').toLowerCase()
  const q = fold(quote).replace(/^[\s."']+|[\s."']+$/g, '')
  const at = q ? fold(text).indexOf(q) : -1
  if (at < 0) return text
  return (
    <>
      {text.slice(0, at)}
      <mark className="rule-quote">{text.slice(at, at + q.length)}</mark>
      {text.slice(at + q.length)}
    </>
  )
}

function RulePanel({ number, quote, onClose }) {
  const [state, setState] = useState({ loading: true })

  useEffect(() => {
    let live = true
    setState({ loading: true })
    getRule(number)
      .then((r) => live && setState({ rule: r }))
      .catch(() => live && setState({ error: true }))
    return () => {
      live = false
    }
  }, [number])

  return (
    <aside className="rule-panel" aria-live="polite">
      <div className="rule-panel-head">
        <h4>Rule {number}</h4>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close rule">
          <X className="h-4 w-4" />
        </button>
      </div>
      {state.loading && <p className="rule-panel-text muted">Opening the rule…</p>}
      {state.error && <p className="rule-panel-text muted">Rule {number} isn't in the current Comprehensive Rules.</p>}
      {state.rule && (
        <>
          <p className="rule-panel-text">
            <Highlighted text={state.rule.text} quote={quote} />
          </p>
          {state.rule.subrules?.length > 0 && (
            <ul className="rule-panel-subs">
              {state.rule.subrules.slice(0, 8).map((s) => (
                <li key={s.rule}>
                  <span className="sub-num">{s.rule}</span> {s.text}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </aside>
  )
}
