// @vitest-environment node
/* Fails when a page gets an English text that hi.json does not have. Add the line there. */
import { pages, textsOf } from './texts'

Object.assign(globalThis, { document: { documentElement: {} } }) // lang.ts sets the language of the page
const { lookUp } = await import('./lang')

const STAYS = ['Proofline', '{0}, SHA-256 {1}', // a name and a fingerprint
  // These are never shown alone. They end up in a longer sentence, which hi.json has.
  '{0} won {1} from {2}, {3}{4}', '{0} in the source’s bid list, on the date sent in.', 'firm', 'is', 's are', 'to {0}', 'all {0}', 'these', 'these names', 'this name', '(conflict)']
/** What a gap can hold, so that "{0} tender{1}" is tried as "7 tenders". */
const FILL = ['7', 's', '', 's are', ' is', 'firm', 'buyer', 'Firm', 'Assam', 'these', '7 changes', 'contractor is', 'contractors are', 'these names']
function known(text: string) {
  const gaps = [...new Set(text.match(/\{\d\}/g))]
  const tryAll = (t: string, i: number): boolean => (i === gaps.length ? !!lookUp(t) : FILL.some((f) => tryAll(t.replaceAll(gaps[i], f), i + 1)))
  return tryAll(text, 0)
}

test('every text on the pages has Hindi', () => {
  const missing = pages().flatMap((f) => textsOf(f).filter((t) => !STAYS.includes(t.whole || t.parts.join()) && !(t.whole && known(t.whole)) && !t.parts.every(known)).map((t) => `${f}:${t.line} ${t.whole || t.parts.join(' | ')}`))
  expect(missing).toEqual([])
})

test('gaps, sentences and named values are put into Hindi, and the source’s own words are kept', () => {
  expect(lookUp('Page 2 of 1,899')).toBe('पेज 2 / 1,899')
  expect(lookUp(' 17 Aug 2022 ')).toBe(' 17 अगस्त 2022 ')
  expect(lookUp('5 bids were recorded. The source does not record a winner.')).toBe('5 बोलियाँ दर्ज हैं। स्रोत में विजेता दर्ज नहीं है।')
  expect(lookUp('Tender ID: 2022_PWD_1')).toBe('टेंडर संख्या: 2022_PWD_1')
  expect(lookUp('Repair of road to Lakhimpur')).toBeNull()
})
