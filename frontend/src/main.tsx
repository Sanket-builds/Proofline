import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BookOpen, Pause, Play } from 'lucide-react'
import { StrictMode, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, NavLink, Route, Routes, useLocation } from 'react-router'
import { useApi, type Meta } from './api'
import Explorer from './Explorer'
import Cases, { CaseBrief, CasePage } from './Cases'
import CompareTenders from './Compare'
import './index.css'
import { setLang, useLang } from './lang'
import { setMotion, useMotion } from './motion'
import Network from './Network'
import Overview from './Overview'
import Quality from './Quality'
import RedFlags from './RedFlags'
import RtiHome, { RtiDrafts } from './Rti'
import Suppliers, { SupplierPage } from './Suppliers'
import { keepFocus, useTitle } from './ui'
import { WordGuide } from './Words'
import Discover from './Discover'

const NAV = [['/', 'Overview'], ['/discover', 'Discover'], ['/tenders', 'Tender Explorer'], ['/red-flags', 'Red Flags'], ['/suppliers', 'Suppliers'], ['/network', 'Relationship Network'], ['/data-quality', 'Data Quality'], ['/cases', 'Investigations'], ['/rti', 'RTI Briefs']] as const

function NotFound() {
  useTitle('Page not found')
  return <div className="p-6"><h1>Page not found</h1><p className="mt-2">Go to the <Link to="/tenders">Tender Explorer</Link> to search for a tender.</p></div>
}

function Shell() {
  const { pathname } = useLocation()
  const meta = useApi<Meta>('/api/meta')
  const [said, setSaid] = useState('')
  const first = useRef(true)
  useEffect(() => {
    const say = () => { if (!first.current) setSaid(document.title.replace(' | Proofline', '')) }
    window.addEventListener('titlechange', say)
    return () => window.removeEventListener('titlechange', say)
  }, [])
  useEffect(() => { // the first page is announced by the browser itself
    if (first.current) { const t = setTimeout(() => { first.current = false }, 1500); return () => clearTimeout(t) }
    keepFocus()
  }, [pathname])
  const motion = useMotion(), lang = useLang()
  const [guide, setGuide] = useState(false)
  const area = pathname.split('/')[1]
  return (
    <div className="flex min-h-dvh flex-col" onPointerDownCapture={(e) => { document.documentElement.style.setProperty('--x', `${e.clientX}px`); document.documentElement.style.setProperty('--y', `${e.clientY}px`) }}>
      <a href="#main" className="btn absolute left-2 top-2 z-40 -translate-y-20 focus:translate-y-0">Skip to content</a>
      <nav aria-label="Main" className="z-30 flex border-b border-line bg-white items-center gap-x-1 max-lg:flex-wrap lg:sticky lg:top-0 lg:h-16 lg:px-4">
        <Link to="/" className="flex items-center gap-2 px-3 py-3 font-head text-2xl font-bold !no-underline"><svg viewBox="0 0 28 28" width="26" height="26" aria-hidden className="mark"><circle cx="12" cy="12" r="10" fill="none" stroke="#12303f" strokeWidth="3" /><path d="M19.5 19.5 L26 26" stroke="#f0a72e" strokeWidth="4" strokeLinecap="round" /><circle cx="12" cy="12" r="3.5" fill="#e2563c" /></svg>Proofline</Link>
        <ul className="flex min-w-0 flex-1 overflow-x-auto max-lg:order-last max-lg:basis-full max-lg:px-2 max-lg:pb-2 lg:justify-end">
          {NAV.map(([to, name]) => (
            <li key={to}><NavLink to={to} end={to === '/'} className={({ isActive }) => `flex min-h-10 items-center whitespace-nowrap rounded-full px-3 text-sm !no-underline ${isActive ? '!text-white bg-blue font-semibold' : '!text-ink hover:bg-wash'}`}>{name}</NavLink></li>
          ))}
        </ul>
        <span className="flex shrink-0 items-center gap-1 max-lg:ml-auto"><button className="grid size-10 place-items-center rounded-full hover:bg-wash" onClick={() => setGuide(true)} aria-label="What the words mean" title="What the words mean"><BookOpen size={18} aria-hidden /></button>
        <span role="group" aria-label="Language" className="flex rounded-full border border-line p-0.5">{([['en', 'English', 'EN'], ['hi', 'हिन्दी', 'हि']] as const).map(([id, name, short]) => <button key={id} lang={id} aria-label={name} aria-pressed={lang === id} onClick={() => setLang(id)} className={`min-h-8 rounded-full px-2.5 text-sm font-semibold ${lang === id ? 'bg-blue text-white' : 'hover:bg-wash'}`}><span className="xl:hidden">{short}</span><span className="max-xl:hidden">{name}</span></button>)}</span></span>
        <button className="grid size-10 shrink-0 place-items-center rounded-full hover:bg-wash max-lg:mr-2" onClick={() => setMotion(!motion)} aria-label={motion ? 'Pause motion' : 'Play motion'} title={motion ? 'Pause motion' : 'Play motion'}>{motion ? <Pause size={17} aria-hidden /> : <Play size={17} aria-hidden />}</button>
      </nav>
      <main id="main" tabIndex={-1} className="flex min-w-0 flex-1 flex-col bg-band">
        <p role="status" className="sr-only">{said}</p>
        <div key={`${area} ${lang}`} className="enter flex-1 bg-page">
        {!!meta.data?.sample && <p className="bg-amberwash px-4 py-2 text-amber">This is a small test build with {meta.data.sample} records per source. Counts are not for the full data.</p>}
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/discover" element={<Discover />} />
          <Route path="/tenders/:ocid?" element={<Explorer />} />
          <Route path="/red-flags" element={<RedFlags />} />
          <Route path="/suppliers" element={<Suppliers />} />
          <Route path="/suppliers/:id" element={<SupplierPage />} />
          <Route path="/network" element={<Network />} />
          <Route path="/data-quality" element={<Quality />} />
          <Route path="/cases" element={<Cases />} />
          <Route path="/cases/:id" element={<CasePage />} />
          <Route path="/cases/:id/brief" element={<CaseBrief />} />
          <Route path="/cases/:id/compare" element={<CompareTenders />} />
          <Route path="/rti" element={<RtiHome />} />
          <Route path="/rti/:id" element={<RtiDrafts />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
        </div>
      </main>
      {guide && <WordGuide onClose={() => setGuide(false)} />}
      {area !== 'tenders' && <footer className="band px-4 py-6 text-sm text-soft print:hidden"><div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-x-10 gap-y-2 sm:px-2"><p>Real public records from Assam and Himachal Pradesh, 2012 to 2023. Risk indicators are not proof of corruption.</p><p>BOQ comparisons require confirmed uploaded quantities and unit prices.</p></div></footer>}
    </div>
  )
}

const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: 1, refetchOnWindowFocus: false } } })
createRoot(document.getElementById('root')!).render(
  <StrictMode><QueryClientProvider client={client}><BrowserRouter><Shell /></BrowserRouter></QueryClientProvider></StrictMode>,
)
