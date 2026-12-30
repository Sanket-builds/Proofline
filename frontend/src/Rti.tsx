import { ChevronLeft, Copy, Download } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useApi, type CaseRow, type Rti } from './api'
import { PageHead } from './art'
import InvestigationWorkspace from './InvestigationWorkspace'
import { tr } from './lang'
import { Failed, Loading, More, Out, PageError, useTitle } from './ui'

export default function RtiHome() {
  useTitle('RTI Briefs')
  const { data, error, refetch } = useApi<CaseRow[]>('/api/cases')
  const ready = data
  return (
    <><PageHead title="RTI Briefs" art="rti" sub="Draft requests under the Right to Information Act, 2005, which you check and send yourself." />
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <section className="panel p-4 sm:p-5"><h2>Choose a case</h2>
        {error ? <Failed error={error} retry={refetch} /> : !ready ? <Loading what="your cases" /> : ready.length ? <ul className="mt-2 divide-y divide-rule">{ready.map((c) => <li key={c.id} className="py-2"><Link to={`/rti/${c.id}`}>{c.title}</Link> <span className="text-sm text-soft">{c.tenders} draft{c.tenders === 1 ? '' : 's'}</span></li>)}</ul>
          : <p className="mt-1">No case has a tender yet. Open one in the <Link to="/tenders">Tender Explorer</Link> and choose “Save to a case”.</p>}</section>
      <More fold title="How the drafts are written"><ul className="max-w-prose list-disc space-y-1.5 pl-5">
        <li>They ask for copies of records. An information officer does not have to answer “why” questions.</li>
        <li>They do not mention our flags. The Act does not ask you to give a reason, and a request is not the place for claims.</li>
        <li>There is one draft for each tender, so each goes to one office about one subject.</li></ul></More>
    </div></>
  )
}

/** The whole letter, line by line, in the chosen language. */
const both = (letter: string) => letter.split('\n').map((l) => { const m = /^(\d+\. )(.*)$/.exec(l); return m ? m[1] + tr(m[2]) : tr(l) }).join('\n')

function Draft({ d }: { d: Rti['drafts'][number] }) {
  const [off, setOff] = useState<number[]>([])
  const [said, setSaid] = useState('')
  const chosen = d.records.filter((_, i) => !off.includes(i))
  const text = both(`${d.before}\n${chosen.map((r, i) => `${i + 1}. ${r.text}`).join('\n')}\n\n${d.after}\n`)
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
    Object.assign(document.createElement('a'), { href: url, download: `RTI ${d.ocid}.txt` }).click()
    URL.revokeObjectURL(url)
    setSaid('Downloaded')
  }
  return (
    <article className="panel p-4 sm:p-5"><h2><Link to={`/tenders/${encodeURIComponent(d.ocid)}`}>{d.title}</Link></h2>
      <div className="mt-4 grid gap-6 lg:grid-cols-2">
        <div className="min-w-0"><fieldset><legend className="font-head text-lg font-semibold">Records to ask for</legend>
          {d.records.map((r, i) => <label key={r.text} className="mt-2 flex gap-2.5"><input type="checkbox" className="mt-1 size-4 shrink-0" checked={!off.includes(i)} onChange={(e) => { setOff(e.target.checked ? off.filter((x) => x !== i) : [...off, i]); setSaid('') }} />
            <span>{r.text}<br /><span className="text-sm text-soft">{r.because ? <>Suggested because of “{r.because.name}”. {r.because.reason}</> : 'Useful for any tender.'}</span></span></label>)}</fieldset>
          <h3 className="mt-5">Before you send it</h3><ul className="mt-1 list-disc space-y-1 pl-5">          <li>Fill in your name, address and the date. Proofline never asks for them or stores them.</li><li>Check the office and address on the department’s website. The office comes from the tender record and may have changed.</li><li>Fee: {d.fee}.</li><li>{d.how}. <Out href={d.source}>{d.state} rules</Out></li></ul></div>
        <div className="min-w-0"><h3>Draft</h3><pre tabIndex={0} role="region" aria-label={`Draft text for ${d.ocid}`} className="mt-2 max-h-[30rem] overflow-auto whitespace-pre-wrap rounded border border-line bg-page p-3 font-sans text-sm">{text}</pre>
          <div className="mt-3 flex flex-wrap items-center gap-2"><button className="btn btn-main" disabled={!chosen.length} onClick={() => navigator.clipboard.writeText(text).then(() => setSaid('Copied'), () => setSaid('Copy failed. Select the text instead'))}><Copy size={16} aria-hidden />Copy text</button><button className="btn" disabled={!chosen.length} onClick={download}><Download size={16} aria-hidden />Download</button><span role="status" className="text-sm text-soft">{chosen.length ? said : 'Choose at least one record'}</span></div></div>
      </div></article>
  )
}

export function RtiDrafts() {
  const { id } = useParams()
  const { data, error, refetch } = useApi<Rti>(`/api/cases/${encodeURIComponent(id ?? '')}/rti`)
  useTitle(data && `RTI drafts: ${data.title}`)
  if (error) return <PageError title="Drafts not shown" error={error} retry={refetch} />
  if (!data) return <Loading what="the drafts" />
  return (
    <><PageHead title={`RTI drafts: ${data.title}`} art="rti" back={<Link to={`/cases/${data.id}`} className="hit gap-1"><ChevronLeft size={16} aria-hidden />Back to the case</Link>} sub={<p>These are drafts, not legal advice. Read each one before sending it. <Out href={data.guide}>Official guide to the Act</Out></p>} />
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <InvestigationWorkspace caseId={id ?? ""} mode="rti" />
      {data.drafts.length ? data.drafts.map((d) => <Draft key={d.ocid} d={d} />) : <p>This case has no tenders in the current data.</p>}
    </div></>
  )
}
