import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export type State = 'TRIGGERED' | 'NOT_TRIGGERED' | 'CANNOT_COMPUTE'
export type Input = { label: string; path: string; raw: unknown; value: unknown; source: string }
export type Peer = { key: string; n: number; p5?: number; median?: number; low?: number; high?: number; total?: number; won?: number; wins?: number; supplier?: string }
export type Tier = 'A' | 'B' | 'NONE' | 'UNKNOWN'
export type Rule = {
  code: string; name: string; question: string; why: string; formula: string; unit: string; version: string
  rule: string; rule_url: string; rule_kind: string; required_fields: string[]; limitations: string[]
}
export type Indicator = Rule & {
  state: State; reason: string | null; value: number | null; threshold: number | null; calculation: string; explanation: string
  inputs: Input[]; peer: Peer | null; problems: string[]; fingerprint: string; ask?: string | null
}
export type RuleStats = Rule & { counts: Record<State, number>; reasons: { reason: string; n: number }[] }
export type Tender = {
  ocid: string; source: string; tender_id: string; title: string; buyer_id: string; buyer: string; org: string; state: string; category: string | null; fy: string | null
  estimate: number | null; award_value: number | null; published: string | null; opens: string | null; clear_days: number | null; supplier: string | null; supplier_id: string | null
  pincode: string | null; place: string | null; bid_list: number | null; bid_field: number | null
  triggered: string[] | null; not_triggered: number; cannot_compute: number; quality: 'CLEAR' | 'CONFLICT' | 'INVALID'; tier: Tier; flags: number
}
export type FullTender = Tender & { description: string; office: string | null; contract_type: string | null; contract_days: number | null; method_raw: string | null; awards: number }
export type Source = { key: string; file: string; sha256: string; title: string; licence: string; site: string; site_name: string; link: string; note?: string; download: string; bytes: number }
export type LedgerRow = { ocid?: string; field: string; original: string | null; normalized: string | null; transformation: string; status: string; reason: string; version?: string }
export type Coverage = { state: string; tenders: number; field: string; present: number }
export type Reissue = { ocid: string; tender_id: string; published: string | null; estimate: number | null; days: number }
export type Detail = {
  tender: FullTender; summary: string; headline: string; timeline: { stage: string; label: string; at: string | null }[]; indicators: Indicator[]; source: Source
  date_problems?: string[];
  earlier: Reissue[]; later: Reissue[]
  winner: { id: string; kind: string; caution: string | null; names: string[]; links: { name_a: string; name_b: string; rule: string; why: string }[] } | null
  buyer_link: { org: string; rule: string | null; why: Record<string, string> }
  bids: { bidder: string | null; status: string | null; submitted: string | null }[]; ledger: LedgerRow[]
  cppp: { award_id: string; portal: string; award_date: string | null; bids: number | null }[]
}
export type Page<T> = { total: number; page: number; size: number; items: T[] }
export type Meta = {
  states: string[]; years: string[]; categories: string[]; buyers: { id: string; name: string; org: string; state: string; n: number }[]
  indicators: { code: string; name: string }[]; sample: number; processed_at: string
}
export type Overview = {
  totals: { tenders: number; buyers: number; first: string; last: string; with_indicator: number; with_conflict: number }
  indicators: RuleStats[]; tiers: Record<Tier, number>; coverage: Coverage[]; window_by_year: { fy: string; days: number; n: number }[]
}
export type Band = 'HIGH' | 'MODERATE' | 'LOW'
export type Concentration = {
  rule: { formula: string; min_awards: number; moderate: number; high: number; rule: string; rule_url: string; version: string }; too_few: number
  buyers: { state: string; org: string; awards: number; total: number; firms: number; hhi: number; band: Band; top: { id: string; name: string; wins: number; share: number }[] }[]
}
export type Quality = {
  statuses: { status: string; n: number; tenders: number }[]; kinds: (LedgerRow & { n: number; tenders: number })[]; coverage: Coverage[]; sources: Source[]
  date_orders: Record<string, number>; run: { processed_at: string; normaliser_version: string; rules_sha256: string }
  bid_counts: { both_present: number; disagree: number; checked: number; list_right: number; field_right: number; linked: number }
}
export type Replay = {
  ocid: string; indicator: Indicator; run: { processed_at: string; normaliser_version: string; rules_sha256: string }
  steps: { key: string; title: string; data: any }[]
  verification: { ok: boolean; checks: { name: string; ok: boolean }[]; recalculated: { state: State; value: number | null; fingerprint: string } }
}
export type LinkRow = { name_a: string; source_a: string; name_b: string; source_b: string; rule: string; merged: boolean }
export type Links = Page<LinkRow> & {
  rules: { rule: string; why: string; auto: boolean; n: number }[]; firms: { names: number; suppliers: number }; buyers: { names: number; organisations: number }
  buyer_links: { state: string; name: string; org: string; rule: string }[]; people_repeated: number
  accuracy: null | {
    labels: { labelled_by: string; pairs: number; merges_between_spellings: number; merged_same: number; merged_different: number; merged_unsure: number; precision: number; precision_range: number[] | null
      same_total: number; same_found: number; recall: number; lookalikes_checked: number; lookalikes_same: number }[]
    people_agree: null | { pairs: number; kappa: number }; companies: { companies: number; wrong_merges: number; spellings: number; agreement: number }
  }
}
export type Supplier = { supplier_id: string; name: string; caution: string | null; spellings: number; sources: string[]; wins: number; value: number | null; uncounted: number; bids: number }
export type SupplierDetail = {
  supplier: Supplier; spellings: { name: string; source: string; wins: number; bids: number }[]
  links: { name_a: string; name_b: string; rule: string; why: string }[]; similar: { id: string; name: string; rule: string; why: string }[]
  buyers: { state: string; org: string; wins: number; value: number | null; uncounted: number; first: string | null; last: string | null }[]
  wins: { ocid: string; title: string; org: string; published: string | null; estimate: number | null; value: number | null; counted: boolean }[]
}
export type CaseStatus = 'TO_REVIEW' | 'REVIEWING' | 'WAITING' | 'CLOSED'
export type CaseRow = { id: number; title: string; status: CaseStatus; created: string; updated: string; tenders: number; evidence: number }
export type CaseDetail = Omit<CaseRow, 'tenders' | 'evidence'> & {
  note: string; log: { at: string; action: string; detail: Record<string, string> }[]; log_check: { ok: boolean; entries: number; broken_at: number | null }
  tenders: {
    ocid: string; item: { id: number; note: string } | null
    tender: null | { ocid: string; tender_id: string; title: string; buyer: string; state: string; published: string | null; estimate: number | null; supplier: string | null; triggered: string[] | null; cannot_compute: number }
    evidence: { id: number; code: string; name: string; note: string; added: string; changed: boolean; saved: { state: State; explanation: string }; current: { state: State; reason: string | null; explanation: string } | null }[]
  }[]
}
export type BriefLine = { text: string; source: string; code?: string; state?: State }
export type Brief = {
  id: number; title: string; status: CaseStatus; note: string; updated: string; notice: string; processed_at: string
  tenders: ({ ocid: string; title: string; notes: { text: string; about: string }[] } & Record<'facts' | 'checks' | 'statistics' | 'missing' | 'unresolved' | 'questions' | 'sources', BriefLine[]>)[]
}
export type Compare = {
  id: number; title: string; notice: string; tenders: { ocid: string; title: string; tender_id: string }[]
  parts: { name: string; rows: { label: string; cells: { text: string; known: boolean; state?: State; code?: string }[] }[] }[]
}
export type Rti = {
  id: number; title: string; guide: string
  drafts: { ocid: string; title: string; state: string; fee: string; how: string; source: string; before: string; after: string; records: { text: string; because: null | { code: string; name: string; reason: string } }[] }[]
}
export type NetNode = { id: string; kind: 'firm' | 'buyer' | 'tender' | 'person'; label: string; sub?: string; firm?: string; org?: string; state?: string; tender?: string }
export type NetEdge = { from: string; to: string; n: number; how: 'won' | 'bid' | 'asked for bids'; firm?: string; org?: string; state?: string; tender?: string }
export type Net = { focus: NetNode; columns: NetNode[][]; edges: NetEdge[]; shown: number; of: number; note: string | null }
export type Raw = { record: unknown; people_coded: number; sha256: string; position: number; source: Source }

export async function get<T>(path: string): Promise<T> {
  let r: Response
  try {
    r = await fetch(path)
  } catch {
    throw new Error('The Proofline server is not answering. Check that it is running, then try again.')
  }
  if (r.ok) return r.json()
  const detail = await r.json().then((x) => x.detail, () => null)
  throw new Error(typeof detail === 'string' ? detail : r.status === 422 ? 'One of the filters has a value that can’t be used.' : `The server returned error ${r.status}.`)
}

export const useApi = <T>(path: string | null, keep = false) =>
  useQuery({ queryKey: [path], queryFn: () => get<T>(path!), enabled: !!path, placeholderData: keep ? keepPreviousData : undefined })

/** Every change goes through here. Afterwards all case screens load again. */
export async function send(method: 'POST' | 'PATCH' | 'DELETE', path: string, body?: unknown) {
  let r: Response
  try {
    r = await fetch(path, { method, headers: { 'content-type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new Error('The Proofline server is not answering. Nothing was saved.')
  }
  if (r.ok) return r.json()
  const detail = await r.json().then((x) => x.detail, () => null)
  throw new Error(typeof detail === 'string' ? detail : r.status === 422 ? 'That text is empty or too long. Nothing was saved.' : `The server returned error ${r.status}. Nothing was saved.`)
}
export function useSend() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ([method, path, body]: [method: 'POST' | 'PATCH' | 'DELETE', path: string, body?: unknown]) => send(method, path, body),
    onSuccess: () => client.invalidateQueries({ predicate: (q) => String(q.queryKey[0]).startsWith('/api/cases') }),
  })
}

/* Display only. Every figure and state comes from the API. */
export const count = (n: number) => n.toLocaleString('en-IN')
const MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')
/** Source times carry no time zone, so the text is split, never converted. */
export function day(s: string | null | undefined, time = false) {
  if (!s) return 'Not recorded'
  const [y, m, d] = s.slice(0, 10).split('-')
  const clock = s.slice(11, 16)
  return `${+d} ${MONTHS[+m - 1]} ${y}${time && clock && clock !== '00:00' ? `, ${clock}` : ''}`
}
export function money(v: number | null | undefined) {
  if (v == null) return 'Not recorded'
  const short = (n: number) => n.toLocaleString('en-IN', { maximumFractionDigits: 2 })
  return v >= 1e7 ? `₹${short(v / 1e7)} crore` : v >= 1e5 ? `₹${short(v / 1e5)} lakh` : `₹${short(v)}`
}
export const show = (v: unknown) => (v == null || v === '' ? 'Not recorded' : Array.isArray(v) ? v.join(', ') : String(v))
export const STATE: Record<State, string> = { TRIGGERED: 'Triggered', NOT_TRIGGERED: 'Not triggered', CANNOT_COMPUTE: 'Can’t compute' }
export const TIER: Record<Tier, string> = { A: 'Tier A', B: 'Tier B', NONE: 'No defined risk indicators triggered', UNKNOWN: 'Can’t compute' }
export const SOURCE: Record<string, string> = { assam: 'Assam', hp: 'Himachal Pradesh' }
export const REASON: Record<string, string> = {
  NOT_APPLICABLE: 'This check does not apply here', MISSING: 'Missing data', CONFLICT: 'Conflicting bidder counts', INVALID: 'A value in the source can’t be used', FEW_PEERS: 'Too few similar tenders',
}
export const CAUTION: Record<string, string> = {
  REPEATED: 'This name appears more than once among the bidders of a single tender, so it may cover more than one bidder.',
  SHORT_NAME: 'This is a short name that several firms could share.',
}
export const CASE_STATUS: Record<CaseStatus, string> = { TO_REVIEW: 'To review', REVIEWING: 'Reviewing', WAITING: 'Waiting for a reply', CLOSED: 'Closed' }
export const FIX: Record<string, string> = { REPAIRED: 'Repaired', INFERRED: 'Inferred', FLAGGED: 'Flagged', CONFLICT: 'Conflict', INVALID: 'Invalid' }
