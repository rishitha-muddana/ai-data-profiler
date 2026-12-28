import { Fragment, useState } from 'react'
import { app, column, key, matches, percent, scores, taxi, usualRange, count, type Column, type Mark, type Match, type Profile, type Way } from './data'

const LABEL: Record<Mark, string> = {
  right: 'Right',
  missed: 'Missed',
  'wrong match': 'Wrong partner',
  'false match': 'Made-up match',
}
const SIGN: Record<Mark, string> = { right: '✓', missed: '–', 'wrong match': '✕', 'false match': '✕' }

export function Matches() {
  const [way, setWay] = useState<Way>('profile')
  const [open, setOpen] = useState<string | null>('tip_amount')
  const score = scores[way]
  return (
    <>
      <div className="match-top">
        <fieldset className="switch">
          <legend>The rules can see</legend>
          <label>
            <input type="radio" name="way" checked={way === 'names'} onChange={() => setWay('names')} />
            <span>Names only</span>
          </label>
          <label>
            <input type="radio" name="way" checked={way === 'profile'} onChange={() => setWay('profile')} />
            <span>Names and profile</span>
          </label>
        </fieldset>
        <p className="tally" aria-live="polite">
          <strong>{score.right} of {score.fields}</strong> fields right
        </p>
      </div>
      <div className="rows-head" aria-hidden="true">
        <span>Yellow taxi</span>
        <span>Uber, Lyft and Via</span>
        <span>Result</span>
      </div>
      <ul className="rows">
        {matches[way].map((m) => (
          <Row key={m.field} match={m} mark={score.marks[m.field]} open={open === m.field} toggle={() => setOpen(open === m.field ? null : m.field)} />
        ))}
      </ul>
    </>
  )
}

function Row({ match, mark, open, toggle }: { match: Match; mark: Mark; open: boolean; toggle: () => void }) {
  const truth = key[match.field]
  const shown = match.partner ?? truth.partner
  const goodWarning = truth.verdict === 'careful'
  return (
    <li className={open ? 'row is-open' : 'row'}>
      <button type="button" aria-expanded={open} onClick={toggle}>
        <code>{match.field}</code>
        <span className={`wire wire-${match.partner ? mark.replace(' ', '-') : 'none'}`} aria-hidden="true" />
        <span className="partner">{match.partner ? <code>{match.partner}</code> : 'No match'}</span>
        <span className={`mark mark-${mark.replace(' ', '-')}`}>
          <span aria-hidden="true">{SIGN[mark]}</span> {LABEL[mark]}
          {match.warning && <span className="warned">{goodWarning ? 'Warned' : 'False warning'}</span>}
        </span>
      </button>
      {open && (
        <div className="detail">
          <p>
            {mark === 'missed' && <>It should have matched <code>{truth.partner}</code>. </>}
            {truth.why}
          </p>
          {match.warning && <p className="warning"><strong>The rules warned:</strong> {match.warning}</p>}
          <div className="facts">
            <Facts column={column(taxi, match.field)} table={taxi} />
            {shown && <Facts column={column(app, shown)} table={app} />}
          </div>
        </div>
      )}
    </li>
  )
}

function Facts({ column: c, table }: { column: Column; table: Profile }) {
  const facts: [string, string][] = [
    ['Missing', percent(c.missing / table.rows)],
    // Counts above 20 are estimates.
    ['Different values', c.distinct > 20 ? `about ${count(c.distinct)}` : count(c.distinct)],
    [c.kind === 'number' ? 'Usual range' : c.kind === 'time' ? 'First to last' : 'Values', usualRange(c, table.rows)],
  ]
  if (c.kind === 'number' && c.missing < table.rows) facts.push(['Exactly zero', percent(c.zeros! / table.rows)])
  if (c.blank) facts.push(['Just spaces', percent(c.blank / table.rows)])
  return (
    <div>
      <h4><code>{c.name}</code></h4>
      <dl>{facts.map(([k, v]) => <Fragment key={k}><dt>{k}</dt><dd>{v}</dd></Fragment>)}</dl>
    </div>
  )
}
