import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { day, money, type Detail, type Indicator, type Net, type Replay, type Rti } from './api'
import { DateSwap } from './art'
import CompareTenders from './Compare'
import { setMotion } from './motion'
import Life from './Life'
import Network from './Network'
import ReplayDialog from './Replay'
import { RtiDrafts } from './Rti'
import Sheets from './Sheets'
import { SupplierPage } from './Suppliers'
import { EvidenceCard } from './TenderDetail'

// SYNTHETIC values, made up for these tests.
const base: Indicator = {
  code: 'F1', name: 'Single bid', question: 'Did only one bidder take part?', why: '', formula: 'number_of_bids = 1', unit: 'bids', version: '1.0', rule: 'Rule', rule_url: 'https://example.org', rule_kind: 'Published indicator',
  required_fields: [], limitations: ['A single bid can be valid.'], state: 'CANNOT_COMPUTE', reason: 'CONFLICT', value: null, threshold: null, calculation: 'Not calculated', explanation: 'Neither is chosen.',
  inputs: [{ label: 'Bids in the bid list', path: 'bids', raw: 1, value: 1, source: 'assam' }, { label: 'Bidder-count field', path: 'field', raw: 4, value: 4, source: 'assam' }], peer: null, problems: [], fingerprint: 'abc',
}
const replay = (ok: boolean): Replay => ({
  ocid: 'x', indicator: base, run: { processed_at: '', normaliser_version: '1.0', rules_sha256: '' },
  steps: [{ key: 'fields', title: 'Fields used', data: base.inputs }, { key: 'result', title: 'Result', data: { state: base.state, reason: base.reason, explanation: base.explanation } }],
  verification: { ok, checks: [{ name: 'Recalculated result matches', ok }], recalculated: { state: base.state, value: null, fingerprint: ok ? 'abc' : 'zzz' } },
})
const open = (r: Replay) => {
  HTMLDialogElement.prototype.showModal = function () { this.open = true }
  vi.stubGlobal('fetch', async () => new Response(JSON.stringify(r), { headers: { 'content-type': 'application/json' } }))
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><ReplayDialog ocid="x" code="F1" title="Synthetic" onClose={() => {}} onRaw={() => {}} /></MemoryRouter></QueryClientProvider>)
}
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test('a conflict shows the reason and both source values', () => {
  render(<EvidenceCard x={base} onReplay={() => {}} />)
  for (const text of ['Can’t compute', 'Conflicting bidder counts']) expect(screen.getByText(text)).toBeTruthy()
  expect(screen.getAllByText('1').length).toBeGreaterThan(0)
  expect(screen.getAllByText('4').length).toBeGreaterThan(0)
})

test('a finished check shows its calculation at once and keeps the formula one click away', () => {
  render(<EvidenceCard x={{ ...base, state: 'TRIGGERED', reason: null, value: 1, calculation: '1 = 1 is true', explanation: 'The record shows 1 bid.' }} onReplay={() => {}} />)
  expect(screen.getByText('1 = 1 is true').closest('details')).toBeNull()
  expect(screen.getByText('number_of_bids = 1').closest('details')).toBeTruthy()
})

test('replay walks through the steps', async () => {
  open(replay(true))
  expect(await screen.findByText(/It matches the stored result/)).toBeTruthy()
  await userEvent.click(screen.getByRole('button', { name: /Next step/ }))
  expect(screen.getByText('Neither is chosen.')).toBeTruthy()
  expect(screen.getByText('Step 2 of 2')).toBeTruthy()
})

test('replay warns when the recalculation does not match', async () => {
  open(replay(false))
  expect(await screen.findByText(/does not match the stored one/)).toBeTruthy()
})

test('an unticked record leaves the RTI draft and the rest are renumbered', async () => {
  const rti: Rti = { id: 1, title: 'Synthetic', guide: 'https://example.org', drafts: [{ ocid: 'x', title: 'Synthetic tender', state: 'Assam', fee: 'Rs 10', how: 'No fixed form', source: 'https://example.org', before: 'Records requested:', after: 'Name:', records: ['First record', 'Second record', 'Third record'].map((text) => ({ text, because: null })) }] }
  vi.stubGlobal('fetch', async () => new Response(JSON.stringify(rti), { headers: { 'content-type': 'application/json' } }))
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/rti/1']}><Routes><Route path="/rti/:id" element={<RtiDrafts />} /></Routes></MemoryRouter></QueryClientProvider>)
  await userEvent.click(await screen.findByRole('checkbox', { name: /Second record/ }))
  expect(screen.getByLabelText('Draft text for x').textContent).toContain('1. First record\n2. Third record')
})

test('tenders that are not like for like carry a warning, also when a group is unknown', async () => {
  const page = async (groups: { text: string; known: boolean }[]) => {
    const data = { id: 1, title: 'Synthetic', notice: 'Not proof', tenders: groups.map((_, i) => ({ ocid: `x${i}`, title: `Tender ${i}`, tender_id: `T${i}` })), parts: [{ name: 'Tender', rows: [{ label: 'Compared with', cells: groups }] }] }
    vi.stubGlobal('fetch', async () => new Response(JSON.stringify(data), { headers: { 'content-type': 'application/json' } }))
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/cases/1/compare']}><Routes><Route path="/cases/:id/compare" element={<CompareTenders />} /></Routes></MemoryRouter></QueryClientProvider>)
    await screen.findByRole('table')
    const warned = !!screen.queryByText(/not like for like/)
    cleanup()
    return warned
  }
  expect(await page([{ text: 'A', known: true }, { text: 'A', known: true }])).toBe(false)
  expect(await page([{ text: 'A', known: true }, { text: 'B', known: true }])).toBe(true)
  expect(await page([{ text: 'No group', known: false }, { text: 'No group', known: false }])).toBe(true)
})

test('a page that cannot be shown still has a heading and its own title', async () => {
  vi.stubGlobal('fetch', async () => new Response(JSON.stringify({ detail: 'No firm with this ID' }), { status: 404 }))
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={['/suppliers/x']}><Routes><Route path="/suppliers/:id" element={<SupplierPage />} /></Routes></MemoryRouter></QueryClientProvider>)
  expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe('Firm not shown')
  expect(document.title).toBe('Firm not shown | Proofline')
})

test('the network says who did what, and offers no link to an individual', async () => {
  const tender = { id: 'tender:x', kind: 'tender' as const, label: 'Synthetic tender', tender: 'x' }
  const net: Net = { focus: tender, shown: 2, of: 2, note: null, columns: [[{ id: 'buyer:A:B', kind: 'buyer', label: 'Synthetic Department', org: 'B', state: 'A' }], [tender], [{ id: 'firm:S1', kind: 'firm', label: 'Synthetic Firm Ltd', firm: 'S1' }, { id: 'person:S2', kind: 'person', label: 'Contractor C-2' }]],
    edges: [{ from: 'buyer:A:B', to: 'tender:x', n: 1, how: 'asked for bids', tender: 'x' }, { from: 'tender:x', to: 'firm:S1', n: 1, how: 'won', tender: 'x' }, { from: 'tender:x', to: 'person:S2', n: 1, how: 'bid', tender: 'x' }] }
  vi.stubGlobal('fetch', async (url: string) => new Response(JSON.stringify(url.startsWith('/api/network') ? net : { states: [], years: [], buyers: [], categories: [], indicators: [] }), { headers: { 'content-type': 'application/json' } }))
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/network?tender=x']}><Network /></MemoryRouter></QueryClientProvider>)
  await userEvent.click(await screen.findByRole('button', { name: 'Table' }))
  await userEvent.click(await screen.findByRole('button', { name: 'Show records: Synthetic Firm Ltd' }))
  expect(screen.getByText('Synthetic Firm Ltd won: Synthetic tender.')).toBeTruthy()
  await userEvent.click(screen.getByRole('button', { name: 'Show records: Contractor C-2' }))
  expect(screen.getByText('Contractor C-2 bid for: Synthetic tender.')).toBeTruthy()
  expect(screen.queryByRole('link', { name: /Contractor C-2/ })).toBeNull()
})

test('amounts and dates are shown the Indian way, without shifting the time', () => {
  expect(money(31535000)).toBe('₹3.15 crore')
  expect(money(250000)).toBe('₹2.5 lakh')
  expect(money(null)).toBe('Not recorded')
  expect(day('2022-08-17T23:59:00', true)).toBe('17 Aug 2022, 23:59')
})

test('motion starts off when the system asks for less of it, and the button is remembered', async () => {
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
  localStorage.clear()
  vi.resetModules()
  await import('./motion')
  expect(document.documentElement.dataset.motion).toBe('off')
  setMotion(true)
  expect(document.documentElement.dataset.motion).toBe('on')
  vi.resetModules()
  await import('./motion')
  expect(document.documentElement.dataset.motion).toBe('on')
})

test('a swapped date is also said in words', () => {
  render(<DateSwap raw="2022-17-08T12:00" />)
  expect(screen.getByText('2022-17-08 becomes 2022-08-17')).toBeTruthy()
})

test('the timeline keeps the recorded order, names what is missing and does not settle a bid count', () => {
  const d = { // SYNTHETIC: a change dated before publication, as some real records have
    timeline: [{ stage: 'Tender', label: 'Published', at: '2023-05-01T10:00:00' }, { stage: 'Tender', label: 'Bidding closes', at: '2023-05-10T14:00:00' }, { stage: 'Tender', label: 'Change recorded: cancelled', at: '2023-04-10T18:11:00' }, { stage: 'Award', label: 'Contract start given in the award', at: null }],
    bids: [{ bidder: 'A', status: null, submitted: '2023-05-09T10:00:00' }, { bidder: 'B', status: null, submitted: null }], indicators: [base],
  } as unknown as Detail
  render(<Life d={d} />)
  expect(screen.getAllByRole('listitem').map((x) => x.textContent)).toEqual(['1Change recorded: cancelled10 Apr 2023, 18:11', '2Published1 May 2023, 10:00', '3Bidding closes10 May 2023, 14:00'])
  expect(screen.getByText('Not recorded: contract start given in the award.')).toBeTruthy()
  expect(screen.getByText(/The envelope is the one bid.*so we do not judge the count/)).toBeTruthy()
  expect(document.querySelectorAll('.a-fall').length).toBe(1)
})

test('a tender with no dates still shows its timeline section', () => {
  render(<Life d={{ timeline: [{ stage: 'Tender', label: 'Published', at: null }], bids: [], indicators: [] } as unknown as Detail} />)
  expect(screen.getByText('Not recorded: published.')).toBeTruthy()
  expect(screen.queryByRole('button')).toBeNull()
})

test('each group gets one paper for every 200 tenders, rounded up, with its exact number', () => {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(900)
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(500)
  const g = (n: number, name: string, colour: number) => ({ n, name, to: '/tenders', colour })
  render(<MemoryRouter><Sheets view="F1" views={{ F1: [g(157, 'triggered', 1), g(943, 'not triggered', 2), g(1, 'cannot compute', 3)] }} className="" /></MemoryRouter>)
  const seen: Record<string, number> = {}
  document.querySelectorAll<HTMLElement>('.sheet').forEach((x) => { seen[x.style.backgroundImage] = (seen[x.style.backgroundImage] ?? 0) + 1 })
  expect(Object.values(seen)).toEqual([1, 5, 1])
  expect(screen.getAllByRole('link').map((x) => x.textContent)).toEqual(['157triggered', '943not triggered', '1cannot compute'])
  vi.restoreAllMocks()
})
