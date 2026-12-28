import { Fragment, useState } from 'react'
import { column, count, pairs, percent, table, usualRange, type Column, type Mark, type Match, type Pair, type Profile, type Way } from './data'

const LABEL: Record<Mark, string> = {
  right: 'Right',
  missed: 'Missed',
  'wrong match': 'Wrong partner',
  'false match': 'Made-up match',
}
const SIGN: Record<Mark, string> = { right: '✓', missed: '–', 'wrong match': '✕', 'false match': '✕' }

/** The row worth opening first: a trap, if this pair of tables has one. */
const firstTrap = (pair: Pair) => Object.keys(pair.truth).find((f) => pair.truth[f].verdict === 'careful') ?? null

export function Matches() {
  const names = Object.keys(pairs)
  const [name, setName] = useState('Comet Rides')
  const [who, setWho] = useState<'rules' | 'ai'>('ai')
  const [sees, setSees] = useState<'names' | 'profile'>('profile')
  const [open, setOpen] = useState<string | null>(firstTrap(pairs['Comet Rides']))
  const pair = pairs[name]
  const result = pair.ways[`${who}_${sees}` as Way]

  return (
    <>
      <div className="controls">
        <label className="pick">
          <span>Match with</span>
          <select
            value={name}
            onChange={(e) => {
              setName(e.target.value)
              setOpen(firstTrap(pairs[e.target.value]))
            }}
          >
            <optgroup label="Real data">
              <option value={names[0]}>Uber, Lyft and Via (real)</option>
            </optgroup>
            <optgroup label="Made-up companies">
              {names.slice(1).map((n) => <option key={n} value={n}>{n}</option>)}
            </optgroup>
          </select>
        </label>
        <Switch legend="Using" name="who" value={who} set={setWho} options={{ rules: 'Rules', ai: 'AI' }} />
        <Switch legend="It can see" name="sees" value={sees} set={setSees} options={{ names: 'Names only', profile: 'Names and profile' }} />
      </div>
      <p className="tally" aria-live="polite">
        <strong>{result.right} of {result.matches.length}</strong> fields right
      </p>
      <div className="rows-head" aria-hidden="true">
        <span>{pair.left}</span>
        <span>{pair.right}</span>
        <span>Result</span>
      </div>
      <ul className="rows">
        {result.matches.map((m) => (
          <Row
            key={m.field}
            pair={pair}
            match={m}
            mark={result.marks[m.field]}
            open={open === m.field}
            toggle={() => setOpen(open === m.field ? null : m.field)}
          />
        ))}
      </ul>
    </>
  )
}

function Switch<T extends string>({ legend, name, value, set, options }: { legend: string; name: string; value: T; set: (v: T) => void; options: Record<T, string> }) {
  return (
    <fieldset className="switch">
      <legend>{legend}</legend>
      {(Object.keys(options) as T[]).map((o) => (
        <label key={o}>
          <input type="radio" name={name} checked={value === o} onChange={() => set(o)} />
          <span>{options[o]}</span>
        </label>
      ))}
    </fieldset>
  )
}

function Row({ pair, match, mark, open, toggle }: { pair: Pair; match: Match; mark: Mark; open: boolean; toggle: () => void }) {
  const truth = pair.truth[match.field]
  const trap = truth.verdict === 'careful'
  const shown = match.partner ?? truth.partner
  const flag = match.warning ? (trap ? 'Trap caught' : 'False warning') : trap && match.partner === truth.partner ? 'Trap not caught' : null
  const css = mark.replace(' ', '-')
  return (
    <li className={open ? 'row is-open' : 'row'}>
      <button type="button" aria-expanded={open} onClick={toggle}>
        <code>{match.field}</code>
        <span className={`wire wire-${match.partner ? css : 'none'}`} aria-hidden="true" />
        <span className="partner">{match.partner ? <code>{match.partner}</code> : 'No match'}</span>
        <span className={`mark mark-${css}`}>
          <span aria-hidden="true">{SIGN[mark]}</span> {LABEL[mark]}
          {flag && <span className={flag === 'Trap caught' ? 'flag' : 'flag flag-bad'}>{flag}</span>}
        </span>
      </button>
      {open && (
        <div className="detail">
          <dl className="says">
            {match.warning && <div><dt>{match.reason ? 'AI’s warning' : 'The rules’ warning'}</dt><dd>{match.warning}</dd></div>}
            {match.reason && <div><dt>AI’s reason</dt><dd>{match.reason}</dd></div>}
            <div>
              <dt>Answer key</dt>
              <dd>
                {mark !== 'right' && <>{truth.partner ? <>The partner is <code>{truth.partner}</code>. </> : <>There’s no partner. </>}</>}
                {truth.why}
              </dd>
            </div>
          </dl>
          <div className="facts">
            <Facts column={column(table(pair.left), match.field)} table={table(pair.left)} />
            {shown && <Facts column={column(table(pair.right), shown)} table={table(pair.right)} />}
          </div>
        </div>
      )}
    </li>
  )
}

function Facts({ column: c, table: t }: { column: Column; table: Profile }) {
  const facts: [string, string][] = [
    ['Missing', percent(c.missing / t.rows)],
    // Counts above 20 are estimates.
    ['Different values', c.distinct > 20 ? `about ${count(c.distinct)}` : count(c.distinct)],
    [c.kind === 'number' ? 'Usual range' : c.kind === 'time' ? 'First to last' : 'Values', usualRange(c, t.rows)],
  ]
  if (c.kind === 'number' && c.missing < t.rows) facts.push(['Exactly zero', percent(c.zeros! / t.rows)])
  if (c.blank) facts.push(['Just spaces', percent(c.blank / t.rows)])
  return (
    <div>
      <h4><code>{c.name}</code></h4>
      <dl>{facts.map(([k, v]) => <Fragment key={k}><dt>{k}</dt><dd>{v}</dd></Fragment>)}</dl>
    </div>
  )
}
