import { AlertTriangle, ChevronRight, CircleHelp, ExternalLink, Flag, Minus, X } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { FIX, STATE, TIER, type Coverage, type Indicator, type State, type Tier } from './api'
import { tr } from './lang'

const LOOK: Record<State, [typeof Flag, string]> = {
  TRIGGERED: [Flag, 'bg-redwash text-red border-red/30'],
  NOT_TRIGGERED: [Minus, 'bg-wash text-blue border-blue/25'],
  CANNOT_COMPUTE: [CircleHelp, 'bg-page text-soft border-line'],
}
export function StateTag({ state, children }: { state: State; children?: ReactNode }) {
  const [Icon, look] = LOOK[state]
  return <span className={`inline-flex shrink-0 items-center gap-1 rounded border px-1.5 py-0.5 text-[13px] font-medium ${look}`}><Icon size={13} aria-hidden />{children ?? STATE[state]}</span>
}

export function FixTag({ status }: { status: string }) {
  const look = status === 'CONFLICT' || status === 'INVALID' ? 'bg-amberwash text-amber border-amber/30' : 'bg-page text-soft border-line'
  return <span className={`inline-block rounded border px-1.5 text-[13px] font-medium ${look}`}>{FIX[status] ?? status}</span>
}

/** A title of its own for every page. The shell reads it out when it changes. */
export function useTitle(title: string | undefined) {
  useEffect(() => {
    if (!title) return
    document.title = `${tr(title)} | Proofline`
    window.dispatchEvent(new Event('titlechange'))
  }, [title])
}

/** When the focused control has just gone away, put focus on the page and not at the very top of the document. */
export const keepFocus = () => setTimeout(() => { if (document.activeElement === document.body) document.getElementById('main')?.focus({ preventScroll: true }) }, 50)

export const Out = ({ href, children }: { href: string; children: ReactNode }) => <a href={href} target="_blank" rel="noreferrer">{children}<span className="whitespace-nowrap">{'\u2060'}<ExternalLink size={13} className="ml-1 inline align-baseline" aria-label="(opens in a new tab)" /></span></a>

/** Detail that most readers do not need at once. `fold` is a full-width row with a heading. */
export function More({ title, children, open, fold, note, id }: { title: string; children: ReactNode; open?: boolean; fold?: boolean; note?: ReactNode; id?: string }) {
  const [start] = useState(open) // only how it starts. After that the reader decides
  return (
    <details open={start} className={fold ? 'fold' : 'more'}>
      <summary><ChevronRight size={16} className="chev shrink-0" aria-hidden />{fold ? <h2 id={id}>{title}</h2> : title}{note != null && <span className="ml-auto pl-3 text-right text-sm font-normal text-soft">{note}</span>}</summary>
      <div className={fold ? 'px-4 pb-4 sm:px-5' : 'pt-2'}>{children}</div>
    </details>
  )
}

/** Holds a wide table. It becomes a tab stop only while it really scrolls, so the keyboard can scroll it. */
export function Wide({ children, className = '' }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const [scrolls, setScrolls] = useState(false)
  useEffect(() => {
    const box = ref.current
    if (!box || !('ResizeObserver' in window)) return
    const look = new ResizeObserver(() => setScrolls(box.scrollWidth > box.clientWidth + 1))
    look.observe(box)
    if (box.firstElementChild) look.observe(box.firstElementChild)
    return () => look.disconnect()
  }, [])
  return <div ref={ref} className={`relative overflow-x-auto ${className}`} {...(scrolls && { tabIndex: 0, role: 'group', 'aria-label': 'Table, scrolls sideways' })}>{children}</div>
}

/** A page that could not be shown. It still has a heading and a title. */
export function PageError({ title, error, retry, children }: { title: string; error: Error; retry?: () => void; children?: ReactNode }) {
  useTitle(title)
  return <div className="p-4 sm:p-6">{children}<h1 className="mt-2">{title}</h1><Failed error={error} retry={retry} /></div>
}

export const Loading = ({ what }: { what: string }) => <p role="status" className="p-6 text-soft">Loading {what}…</p>

export function Failed({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div role="alert" className="panel m-4 flex flex-wrap items-center gap-3 border-amber/40 bg-amberwash p-4">
      <AlertTriangle size={18} className="text-amber" aria-hidden /><p>{error.message}</p>
      {retry && <button className="btn" onClick={retry}>Try again</button>}
    </div>
  )
}

export function Dialog({ title, sub, onClose, children, small }: { title: string; sub?: string; onClose: () => void; children: ReactNode; small?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} aria-label={title} onClose={onClose} onClick={(e) => e.target === ref.current && ref.current?.close()}
      className={`m-auto rounded-2xl bg-white text-ink ${small ? 'max-h-[92dvh] w-[min(560px,96vw)]' : 'h-[92dvh] w-[min(1080px,96vw)]'}`}>
      <div className="flex h-full flex-col">
        <header className="band flex items-start justify-between gap-4 px-5 py-3">
          <div className="min-w-0"><h2 className="font-bold">{title}</h2>{sub && <p className="truncate text-sm text-soft">{sub}</p>}</div>
          <button className="btn w-10 shrink-0 px-0" onClick={() => ref.current?.close()} aria-label="Close"><X size={18} aria-hidden /></button>
        </header>
        <div className="min-h-0 flex-1 overflow-auto">{children}</div>
      </div>
    </dialog>
  )
}

/** Bidding days as blocks, for the opening story. */
export function WindowRuler({ x }: { x: Indicator }) {
  if (x.value == null || x.threshold == null) return null
  const days = Math.ceil(Math.max(x.value, x.threshold)), hit = x.state === 'TRIGGERED'
  return (
    <figure className="my-3">
      <div role="img" aria-label={`${x.value} clear days. Rule minimum: ${x.threshold} days`} className="mark flex">{Array.from({ length: days }, (_, i) => (
        <span key={i} className="min-w-0 flex-1 p-0.5 sm:p-1"><span className={`block h-14 rounded-[4px] sm:h-24 ${i < x.value! ? `a-pop ${hit ? 'bg-flame' : 'bg-not'}` : 'border-2 border-dashed border-[#9db4c1]'}`} style={{ animationDelay: `${i * 0.06}s` }} /></span>))}</div>
      <figcaption className="mt-1 text-sm text-soft">One block for each day</figcaption>
    </figure>
  )
}

/** One value against the marks it is judged by. `all` are the other checks of the tender, so both limits on bidding time show together. */
export function ThresholdBar({ x, all = [] }: { x: Indicator; all?: Indicator[] }) {
  if (x.value == null || x.state === 'CANNOT_COMPUTE') return null
  const time = x.unit === 'clear days', limit = (code: string) => (x.code === code ? x : all.find((i) => i.code === code))?.threshold
  const marks = time ? [{ at: limit('F2a'), name: 'Assam Rule 24(A)(iii): {} days', top: true }, { at: limit('F2b'), name: 'Shortest 5% of similar tenders: {} days', top: false }]
    : x.code === 'F4' ? [{ at: x.threshold, name: 'Mark: {}%', top: true }] : []
  const shown = marks.filter((m): m is typeof m & { at: number } => m.at != null)
  if (!shown.length) return null
  const max = time ? Math.max(x.value, ...shown.map((m) => m.at)) * 1.12 : 1
  const at = (v: number) => (100 * v) / max, says = (v: number) => (time ? String(+v.toFixed(1)) : (100 * v).toFixed(v === x.value ? 1 : 0))
  const hit = x.state === 'TRIGGERED', own = time ? `${says(x.value)} clear days` : `${says(x.value)}% of the buyer’s awards`
  const label = (m: (typeof shown)[number]) => <span key={m.name} className="absolute whitespace-nowrap text-sm font-medium" style={{ left: `${at(m.at)}%`, transform: `translateX(-${at(m.at)}%)` }}>{m.name.replace('{}', says(m.at))}</span>
  return (
    <figure className="my-4" aria-label="Value and limits">
      <div className="relative h-6">{shown.filter((m) => m.top).map(label)}</div>
      <div aria-hidden className="mark relative h-5 rounded-full bg-rule"><span className={`a-growx block h-full rounded-full ${hit ? 'bg-flame' : 'bg-not'}`} style={{ width: `${at(x.value)}%` }} />
        {shown.map((m) => <i key={m.name} className={`absolute -bottom-1 -top-1 w-1 -translate-x-1/2 rounded ${m.top ? 'bg-ink' : 'bg-marigold'}`} style={{ left: `${at(m.at)}%` }} />)}</div>
      <div className="relative mt-1 h-6">{shown.filter((m) => !m.top).map(label)}</div>
      <figcaption className={`font-head text-2xl font-bold leading-none ${hit ? 'text-red' : 'text-blue'}`}>{own}</figcaption>
    </figure>
  )
}

/** Tabs that follow the usual keyboard pattern: one stop, then the arrow keys. */
export function Tabs({ label, tabs, at, go, children }: { label: string; tabs: (readonly [id: string, name: string, n?: number])[]; at: string; go: (id: string) => void; children: ReactNode }) {
  const row = useRef<HTMLDivElement>(null)
  const key = (e: React.KeyboardEvent) => {
    const i = tabs.findIndex(([id]) => id === at), n = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key]
    if (n === undefined) return
    e.preventDefault()
    const to = (n + tabs.length) % tabs.length
    go(tabs[to][0])
    ;(row.current!.children[to] as HTMLElement).focus()
  }
  return (
    <div>
      <div ref={row} role="tablist" aria-label={label} onKeyDown={key} className="flex gap-1 overflow-x-auto overflow-y-hidden border-b border-line">{tabs.map(([id, name, n]) => (
        <button key={id} role="tab" id={`tab-${id}`} aria-selected={id === at} aria-controls="tabpanel" tabIndex={id === at ? 0 : -1} onClick={() => go(id)}
          className={`flex min-h-11 items-center gap-1.5 whitespace-nowrap border-b-[3px] px-3 text-[15px] font-semibold sm:px-4 ${id === at ? 'border-blue text-blue' : 'border-transparent text-soft hover:text-ink'}`}>{name}{n != null && <span className="rounded-full bg-wash px-1.5 text-sm">{n}</span>}</button>))}</div>
      <div key={at} id="tabpanel" role="tabpanel" aria-labelledby={`tab-${at}`} tabIndex={0} className="step pt-6">{children}</div>
    </div>
  )
}

/** A choice between two or more views of the same thing. */
export const Switch = <T extends string>({ label, at, go, items }: { label: string; at: T; go: (v: T) => void; items: (readonly [T, string])[] }) => (
  <div role="group" aria-label={label} className="flex w-fit rounded-full border border-line bg-white p-0.5">{items.map(([id, name]) => (
    <button key={id} aria-pressed={at === id} onClick={() => go(id)} className={`min-h-9 rounded-full px-3.5 text-sm font-semibold ${at === id ? 'bg-blue text-white' : 'text-ink hover:bg-wash'}`}>{name}</button>))}</div>
)

export function TierTag({ tier }: { tier: Tier }) {
  const look = { A: 'bg-red text-white', B: 'bg-marigold text-ink', NONE: 'bg-wash text-soft', UNKNOWN: 'bg-rule text-soft' }[tier]
  return <span title={TIER[tier]} className={`mark relative grid size-9 shrink-0 place-items-center rounded-lg font-head text-xl font-bold leading-none ${look}`}><span aria-hidden>{{ A: 'A', B: 'B', NONE: '–', UNKNOWN: '?' }[tier]}</span><span className="sr-only">{TIER[tier]}</span></span>
}

/** The award as a share of the estimate, against the usual range for similar tenders. */
export function PriceRuler({ x }: { x: Indicator }) {
  if (x.code !== 'F3' || x.value == null || x.peer?.low == null || x.peer.high == null) return null
  const low = Math.max(0, x.peer.low), high = x.peer.high
  const top = Math.max(x.value, high, 1) * 1.1
  const px = (v: number) => (v / top) * 600
  const pct = (v: number) => `${(100 * v).toFixed(1)}%`
  const color = x.state === 'TRIGGERED' ? 'var(--color-flame)' : 'var(--color-not)'
  return (
    <figure className="my-3">
      <svg viewBox="0 0 600 44" preserveAspectRatio="none" className="block h-11 w-full" role="img" aria-label={`Award ${pct(x.value)} of the estimate. Usual range ${pct(low)} to ${pct(high)}.`}>
        <rect x={px(low)} y="4" width={px(high) - px(low)} height="28" fill="var(--color-unknown)" opacity="0.7" />
        <rect className="a-growx" x="0" y="12" width={px(x.value)} height="12" fill={color} />
        <line x1="0" x2="600" y1="34" y2="34" stroke="#738e9e" vectorEffect="non-scaling-stroke" />
        <line x1={px(1)} x2={px(1)} y1="2" y2="42" stroke="var(--color-ink)" strokeWidth="2" strokeDasharray="3 3" vectorEffect="non-scaling-stroke" />
        <line x1={px(x.value)} x2={px(x.value)} y1="0" y2="34" stroke={color} strokeWidth="5" vectorEffect="non-scaling-stroke" />
      </svg>
      <figcaption className="mt-1 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <span className="flex items-center gap-1.5"><i className="mark h-3.5 w-1" style={{ background: color }} />This award: <b>{pct(x.value)} of the estimate</b></span>
        <span className="flex items-center gap-1.5"><i className="mark h-3 w-4 bg-unknown/55" />Usual range: <b>{pct(low)} to {pct(high)}</b></span>
        <span className="flex items-center gap-1.5"><i className="mark h-3.5 border-l-2 border-dashed border-ink" />Equal to the estimate</span>
      </figcaption>
    </figure>
  )
}

/** What each source says about the number of bids, side by side. */
export function BidCounts({ x }: { x: Indicator }) {
  const found = x.inputs.filter((i) => i.path && typeof i.value === 'number' && /bid/i.test(i.label))
  if (x.code !== 'F1' || !found.length) return null
  const clash = x.reason === 'CONFLICT'
  return (
    <ul className={`my-3 flex flex-wrap gap-3 ${clash ? 'a-clash' : ''}`}>{found.map((i, n) => (
      <li key={i.path} style={{ animationDelay: `${n * 0.12}s` }} className={`a-pop flex min-w-28 flex-col rounded-xl border-2 px-4 py-2 ${clash ? 'border-amber/40 bg-amberwash' : 'border-line bg-page'}`}><b className="font-head text-5xl font-bold leading-none">{String(i.value)}</b><span className="mt-1 text-sm text-soft">{i.label}</span></li>
    ))}</ul>
  )
}

export function CoverageTable({ rows }: { rows: Coverage[] }) {
  const states = [...new Set(rows.map((r) => r.state))]
  return (
    <Wide>
      <table className="table w-full">
        <caption className="sr-only">Share of tenders that have each field, by state</caption>
        <thead><tr><th scope="col">Field</th>{states.map((s) => <th scope="col" key={s}>{s}</th>)}</tr></thead>
        <tbody>{[...new Set(rows.map((r) => r.field))].map((f) => (
          <tr key={f}><td>{f}</td>{states.map((s) => {
            const r = rows.find((x) => x.field === f && x.state === s)!
            const share = (100 * r.present) / r.tenders
            return <td key={s}><div className="flex items-center gap-3"><span className="mark h-3 w-24 shrink-0 overflow-hidden rounded-full bg-rule"><span className="a-growx block h-full rounded-full bg-not" style={{ width: `${share}%` }} /></span>
              <span className={share < 50 ? 'font-semibold' : ''}>{share === 100 ? '100' : Math.min(99.9, share).toFixed(1)}%</span></div></td>
          })}</tr>
        ))}</tbody>
      </table>
    </Wide>
  )
}
