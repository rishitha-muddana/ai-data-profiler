// Everything on the page comes from the project's saved results. No result is typed in by hand.
import matchFile from '../../results/matches.json'
import tipFile from '../../results/nyc/tips.json'
import appFile from '../../results/nyc/uber_lyft_via.json'
import taxiFile from '../../results/nyc/yellow_taxi.json'
import scaleFile from '../../results/scale.json'
import scoreFile from '../../results/scores.json'

export type Way = 'rules_names' | 'rules_profile' | 'ai_names' | 'ai_profile'
export type Mark = 'right' | 'missed' | 'wrong match' | 'false match'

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
  columns: Column[]
  order: { first: string; second: string; rows_out_of_order: number }[]
}

export type Match = {
  field: string
  partner: string | null
  score: number
  meaning: string | null
  reason: string | null
  warning: string | null
}

export type Truth = { partner: string | null; verdict: 'same' | 'careful' | 'none'; why: string }

export type Pair = {
  left: string
  right: string
  truth: Record<string, Truth>
  ways: Record<Way, { right: number; marks: Record<string, Mark>; matches: Match[] }>
}

export type Total = {
  fields: number
  right: number
  partners_in_key: number
  partners_found: number
  wrong_match: number
  false_match: number
  traps_in_key: number
  traps_warned: number
  false_warnings: number
}

export const taxi = taxiFile as unknown as Profile
export const app = appFile as unknown as Profile
export const pairs = matchFile as unknown as Record<string, Pair>
export const tips = tipFile
export const scale = scaleFile

type Run = 'rules_names' | 'rules_profile' | 'ai_names_1' | 'ai_names_2' | 'ai_profile_1' | 'ai_profile_2'
export const madeUp = scoreFile.made_up as unknown as Record<Run, { total: Total }>
export const nyc = scoreFile.nyc as unknown as Record<string, { right: number; fields: number }>

const files = import.meta.glob<Profile>('../../results/made_up/profiles/*.json', { eager: true, import: 'default' })
const tables: Record<string, Profile> = Object.fromEntries(
  [taxi, app, ...Object.values(files)].map((p) => [p.table, p]),
)
export const table = (name: string) => tables[name]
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
