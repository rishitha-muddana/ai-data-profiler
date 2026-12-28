// Everything on the page comes from these files. Nothing is typed in by hand.
import keyFile from '../../answer_key/nyc_trips.json'
import matchFile from '../../results/nyc/matches.json'
import scoreFile from '../../results/nyc/scores.json'
import tipFile from '../../results/nyc/tips.json'
import appFile from '../../results/nyc/uber_lyft_via.json'
import taxiFile from '../../results/nyc/yellow_taxi.json'

export type Way = 'names' | 'profile'

export type Column = {
  name: string
  kind: 'number' | 'time' | 'text' | 'other'
  missing: number
  distinct: number
  zeros?: number
  blank?: number
  min?: number | string
  max?: number | string
  quantiles?: number[] | null
  values?: { value: string | number; rows: number }[]
}

export type Profile = {
  table: string
  rows: number
  duplicate_rows: number
  columns: Column[]
  findings: { column: string | null; rule: string; text: string; rows?: number }[]
  order: { first: string; second: string; rows_out_of_order: number }[]
}

export type Match = {
  field: string
  partner: string | null
  score: number
  closest?: string
  taken?: boolean
  warning: string | null
}

export type Mark = 'right' | 'missed' | 'wrong match' | 'false match'

export type Score = {
  fields: number
  right: number
  partners_in_key: number
  partners_found: number
  missed: number
  false_match: number
  wrong_match: number
  traps_in_key: number
  traps_warned: number
  false_warnings: string[]
  marks: Record<string, Mark>
}

export type Truth = { partner: string | null; verdict: 'same' | 'careful' | 'none'; why: string }

export const taxi = taxiFile as unknown as Profile
export const app = appFile as unknown as Profile
export const matches = matchFile as unknown as Record<Way, Match[]>
export const scores = scoreFile as unknown as Record<Way, Score> & {
  threshold: number
  improved_later: Record<Way, Score>
}
export const key = keyFile.fields as Record<string, Truth>
export const tips = tipFile

export const column = (p: Profile, name: string) => p.columns.find((c) => c.name === name)!

export const count = (n: number) => n.toLocaleString('en-US')

/** Never rounds to 0% or 100% unless it's exactly that. */
export function percent(share: number) {
  if (share === 0 || share === 1) return `${share * 100}%`
  if (share < 0.001) return 'under 0.1%'
  if (share > 0.999) return share > 0.9999 ? 'over 99.99%' : `${(share * 100).toFixed(2)}%`
  return `${(share * 100).toFixed(1)}%`
}

/** The range that covers the middle 90% of values. */
export function usualRange(c: Column, rows: number) {
  if (c.missing === rows) return 'No values'
  if (c.kind === 'number' && c.quantiles) {
    const [low, high] = [c.quantiles[1], c.quantiles[5]].map((n) => n.toLocaleString('en-US', { maximumFractionDigits: 2 }))
    return low === high ? `Almost always ${low}` : `${low} to ${high}`
  }
  if (c.kind === 'time') return `${String(c.min).slice(0, 10)} to ${String(c.max).slice(0, 10)}`
  if (c.values?.length) return c.values.slice(0, 3).map((v) => (String(v.value).trim() === '' ? 'blank' : v.value)).join(', ')
  return `${count(c.distinct)} different codes`
}
