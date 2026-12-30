import { CheckCircle2, ChevronLeft, Columns3, FileText, Printer, Trash2, TriangleAlert } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { CASE_STATUS, count, day, money, useApi, useSend, type Brief, type BriefLine, type CaseDetail, type CaseRow, type CaseStatus } from './api'
import { PageHead } from './art'
import InvestigationWorkspace from './InvestigationWorkspace'
import { tr } from './lang'
import { Failed, keepFocus, Loading, Out, PageError, StateTag, useTitle } from './ui'

/** Times in the log are UTC. Shown in the reader's own time zone. */
const when = (s: string) => new Date(s).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
const some = (n: number, word: string) => `${count(n)} ${word}${n === 1 ? '' : 's'}`

export default function Cases() {
  useTitle('Investigations')
  const { data, error, refetch } = useApi<CaseRow[]>('/api/cases')
  const send = useSend(), go = useNavigate()
  return (
    <><PageHead title="Investigations" art="cases" sub="Cases stay on this computer, and anyone who uses it can read them." />
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <form className="panel flex flex-wrap items-end gap-3 p-4" onSubmit={async (e) => { e.preventDefault(); const r = await send.mutateAsync(['POST', '/api/cases', { title: String(new FormData(e.currentTarget).get('title')).trim() }]).catch(() => null); if (r) go(`/cases/${r.id}`) }}>
        <label className="min-w-0 grow text-sm font-medium">New case<input name="title" required maxLength={120} pattern=".*\S.*" placeholder="For example: Short bidding times, 2022" className="field mt-1 font-normal" /></label>
        <button className="btn btn-main" disabled={send.isPending}>Create case</button>
      </form>
      {send.error && <Failed error={send.error} />}
      {error ? <Failed error={error} retry={refetch} /> : !data ? <Loading what="your cases" /> : data.length === 0 ? <p>No cases yet. Create one here, or open a tender and choose “Save to a case”.</p> : (
        <ul className="grid gap-x-5 gap-y-8 pt-4 sm:grid-cols-2 lg:grid-cols-3">{data.map((c) => (
          <li key={c.id} className="relative"><span aria-hidden className="absolute -top-3 left-0 h-6 w-28 rounded-t-xl bg-blue" /><Link to={`/cases/${c.id}`} className="relative flex h-full flex-col rounded-xl rounded-tl-none border-t-8 border-blue bg-white p-5 text-ink !no-underline hover:bg-wash">
            <span className="font-head text-xl font-bold leading-tight">{c.title}</span><span className="mt-1 text-sm text-soft">{CASE_STATUS[c.status]}. Changed {when(c.updated)}</span>
            <span className="mt-auto pt-4"><b className="font-head text-3xl">{c.tenders}</b> tender{c.tenders === 1 ? '' : 's'}, <b className="font-head text-3xl">{c.evidence}</b> saved evidence</span></Link></li>))}</ul>
      )}
    </div></>
  )
}

/** Saved only when the person presses Save, so nothing is stored by accident. */
function Note({ label, value, save, rows = 3 }: { label: string; value: string; save: (text: string) => Promise<unknown>; rows?: number }) {
  const [text, setText] = useState(value)
  const [state, setState] = useState('')
  const dirty = text.trim() !== value
  const box = useRef<HTMLTextAreaElement>(null)
  return (
    <form onSubmit={(e) => { e.preventDefault(); setState('Saving…'); save(text.trim()).then(() => { setState('Saved'); box.current?.focus() }, // the button goes away, so focus returns to the text
         (err: Error) => setState(err.message)) }}>
      <label className="block text-sm font-medium">{label}<textarea ref={box} className="field mt-1 py-2 font-normal" rows={rows} maxLength={5000} value={text} onChange={(e) => { setText(e.target.value); setState('') }} /></label>
      <div className="mt-1.5 flex items-center gap-3 text-sm">{dirty && <button className="btn btn-main">Save note</button>}<span role="status" className="text-soft">{dirty && !state ? 'Not saved yet' : state}</span></div>
    </form>
  )
}

export function CasePage() {
  const { id } = useParams()
  const path = `/api/cases/${encodeURIComponent(id ?? '')}`
  const { data: c, error, refetch } = useApi<CaseDetail>(path)
  const send = useSend(), go = useNavigate()
  useTitle(c && `${c.title}, case`)
  const back = <Link to="/cases" className="hit gap-1"><ChevronLeft size={16} aria-hidden />All cases</Link>
  if (error) return <PageError title="Case not shown" error={error} retry={refetch}>{back}</PageError>
  if (!c) return <Loading what="the case" />
  const remove = (item: number, what: string) => window.confirm(tr(`Remove ${what} from this case? Its notes are deleted too.`)) && send.mutate(['DELETE', `${path}/items/${item}`], { onSuccess: () => setTimeout(keepFocus, 300) })
  return (
    <><PageHead title={c.title} back={back} art="cases">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm font-medium">Status<select className="field mt-1 font-normal" value={c.status} onChange={(e) => send.mutate(['PATCH', path, { status: e.target.value as CaseStatus }])}>{Object.entries(CASE_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          {c.tenders.length > 0 && <><Link className="btn btn-main" to={`/cases/${c.id}/brief`}><FileText size={16} aria-hidden />Open the brief</Link><Link className="btn btn-main" to={`/rti/${c.id}`}><FileText size={16} aria-hidden />RTI drafts</Link></>}
          {c.tenders.length > 1 && <Link className="btn" to={`/cases/${c.id}/compare`}><Columns3 size={16} aria-hidden />Compare tenders</Link>}
          <button className="btn text-red" onClick={async () => { if (window.confirm(tr(`Delete the case “${c.title}” with all its notes? This can’t be undone.`)) && await send.mutateAsync(['DELETE', path]).catch(() => null)) go('/cases') }}><Trash2 size={16} aria-hidden />Delete case</button>
        </div>
      </PageHead>
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      {send.error && <Failed error={send.error} />}
      <section className="panel p-4"><Note label="Case note" value={c.note} save={(note) => send.mutateAsync(['PATCH', path, { note }])} rows={4} /></section>

      <div className="flex flex-wrap gap-3"><Link className="btn" to={`/cases/${c.id}/brief`}>Open the brief</Link><Link className="btn" to={`/cases/${c.id}/compare`}>BOQ comparison</Link><Link className="btn" to={`/rti/${c.id}`}>RTI responses</Link></div>
      <InvestigationWorkspace caseId={c.id} />
      {c.tenders.length === 0 && <section className="panel p-5"><p className="font-medium">This case has no tenders yet.</p><p className="mt-1">Open one in the <Link to="/tenders">Tender Explorer</Link> and choose “Save to a case”.</p></section>}
      {c.tenders.map(({ ocid, tender: t, item, evidence }) => (
        <section key={ocid} className="panel p-4 sm:p-5" aria-label={t ? `${t.title}, ${t.tender_id}` : ocid}>
          <div className="flex items-start justify-between gap-3"><div className="min-w-0"><h2>{t ? <Link to={`/tenders/${encodeURIComponent(ocid)}`}>{t.title}</Link> : ocid}</h2>
            {t ? <p className="text-soft">{t.buyer}, {t.state}. Published {day(t.published)}. Estimate: {money(t.estimate)}.</p> : <p className="text-amber">This tender is not in the current data. Your notes are kept.</p>}</div>
            {item && <button className="btn shrink-0" onClick={() => remove(item.id, 'this tender and its saved evidence')} aria-label={`Remove ${t?.title ?? ocid}`}><Trash2 size={16} aria-hidden /><span className="max-sm:hidden">Remove</span></button>}</div>
          {evidence.length === 0 ? <p className="mt-3 text-sm text-soft">No evidence saved. The brief still includes every check on this tender.</p> : <ul className="mt-4 space-y-4">{evidence.map((e) => (
            <li key={e.id} className="border-l-4 border-line pl-3"><div className="flex flex-wrap items-center gap-2"><h3>{e.name}</h3><StateTag state={e.saved.state} /></div>
              <p className="mt-1">{e.saved.explanation}</p>
              {e.changed && <p className="mt-1 flex gap-2 text-amber"><TriangleAlert size={16} className="mt-1 shrink-0" aria-hidden />{e.current ? <>The result has changed since you saved it on {when(e.added)}. It now says: {e.current.explanation}</> : 'This check no longer exists in the current data.'}</p>}
              <p className="my-1.5 flex flex-wrap gap-x-4 text-sm"><Link className="hit" to={`/tenders/${encodeURIComponent(ocid)}?replay=${e.code}`}>Replay evidence<span className="sr-only">: {e.name}</span></Link><button className="hit text-blue underline underline-offset-2" onClick={() => remove(e.id, `“${e.name}”`)}>Remove this evidence<span className="sr-only">: {e.name}</span></button></p>
              <Note label={`Note on “${e.name}”`} value={e.note} save={(note) => send.mutateAsync(['PATCH', `${path}/items/${e.id}`, { note }])} rows={2} /></li>
          ))}</ul>}
          {item && <div className="mt-4"><Note label="Note on this tender" value={item.note} save={(note) => send.mutateAsync(['PATCH', `${path}/items/${item.id}`, { note }])} rows={2} /></div>}
        </section>
      ))}

      <details className="panel p-4"><summary className="font-semibold">History ({c.log.length})</summary>
        <p className={`mt-2 flex items-center gap-2 ${c.log_check.ok ? 'text-teal' : 'text-red'}`}>{c.log_check.ok ? <CheckCircle2 size={16} aria-hidden /> : <TriangleAlert size={16} aria-hidden />}{c.log_check.ok ? `The log of ${some(c.log_check.entries, 'change')} across all cases is unbroken.` : `The log was altered outside the app at entry ${c.log_check.broken_at}. Do not rely on it.`}</p>
        <p className="mt-1 max-w-prose text-sm text-soft">Each entry carries a fingerprint of the one before it, so a later edit shows. Someone who can rewrite the whole file could still rebuild it. The text of notes is not kept here.</p>
        <ol className="mt-3 space-y-1 text-sm">{c.log.map((l, i) => <li key={i}><span className="text-soft">{when(l.at)}</span> {l.action}{l.detail.status && `: ${CASE_STATUS[l.detail.status as CaseStatus]}`}{l.detail.ocid && `: ${l.detail.ocid}`}{l.detail.code && `, ${l.detail.code}`}</li>)}</ol></details>
    </div></>
  )
}

const PARTS = [['facts', 'Facts from the source'], ['checks', 'Checks against rules and recorded events'], ['statistics', 'Comparison with similar tenders'], ['missing', 'Missing information'], ['unresolved', 'Unresolved inconsistencies'], ['questions', 'Questions to clarify'], ['sources', 'Sources']] as const

const Line = ({ l, ocid }: { l: BriefLine; ocid: string }) => (
  <li className="wrap-anywhere">{l.text}{l.state === 'TRIGGERED' && <b> (triggered)</b>}<br /><span className="text-sm text-soft">Source: {l.source.startsWith('http') ? <Out href={l.source}>{l.source}</Out> : l.source}{l.code && l.state && <span className="noprint"> <Link to={`/tenders/${encodeURIComponent(ocid)}?replay=${l.code}`}>Replay</Link></span>}</span></li>
)

export function CaseBrief() {
  const { id } = useParams()
  const { data: b, error, refetch } = useApi<Brief>(`/api/cases/${encodeURIComponent(id ?? '')}/brief`)
  useTitle(b && `Brief: ${b.title}`)
  if (error) return <PageError title="Brief not shown" error={error} retry={refetch} />
  if (!b) return <Loading what="the brief" />
  return (
    <div className="mx-auto max-w-4xl space-y-6 bg-white p-4 sm:p-8 print:max-w-none print:p-0">
      <div className="noprint flex flex-wrap items-center justify-between gap-3"><Link to={`/cases/${b.id}`} className="hit gap-1"><ChevronLeft size={16} aria-hidden />Back to the case</Link><button className="btn btn-main" onClick={() => window.print()}><Printer size={16} aria-hidden />Print or save as PDF</button></div>
      <header><h1>{b.title}</h1><p className="mt-1 text-soft">Proofline case brief. {CASE_STATUS[b.status]}. {some(b.tenders.length, 'tender')}. Data processed on {day(b.processed_at)}.</p><p className="mt-3 font-semibold">{b.notice}</p></header>
      {b.note && <section><h2>Note by the case author</h2><p className="text-sm text-soft">Written by a person and not checked by Proofline.</p><p className="mt-1 whitespace-pre-wrap">{b.note}</p></section>}
      {b.tenders.map((t) => <article key={t.ocid} className="space-y-4 border-t-2 border-ink pt-4"><h2>{t.title}</h2>
        {PARTS.map(([k, name]) => <section key={k}><h3>{name}</h3>{t[k].length ? <ul className="mt-1 list-disc space-y-1.5 pl-5">{t[k].map((l, i) => <Line key={i} l={l} ocid={t.ocid} />)}</ul> : <p className="text-soft">None.</p>}</section>)}
        {t.notes.length > 0 && <section><h3>Notes by the case author</h3><p className="text-sm text-soft">Written by a person and not checked by Proofline.</p><ul className="mt-1 list-disc space-y-1.5 pl-5">{t.notes.map((n, i) => <li key={i} className="whitespace-pre-wrap">{n.about}: {n.text}</li>)}</ul></section>}
      </article>)}
      <InvestigationWorkspace caseId={b.id} mode="brief" />
      {b.tenders.length === 0 && <p>This case has no tenders in the current data, so there is nothing to report.</p>}
    </div>
  )
}
