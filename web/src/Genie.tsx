// The chat with Genie. The server decides everything; this shows its steps, words and choices as they arrive.
import { ArrowRight, Check, Lock, MessageSquarePlus, Mic, ReceiptIndianRupee, SendHorizontal, ShieldX, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, chat, type GenieDish, type GenieReply, type Order, type Step } from './api'
import { useApp } from './app-context'
import { Photo } from './photo'
import { Docket } from './Checkout'
import { baseName, best, greeting, rupees } from './food'
import { VegMark } from './parts'
import { play } from './sound'

const STEP: Record<string, string> = {
  search_restaurants: 'Searched dishes', get_menu: 'Read the menu', add_to_cart: 'Updated the cart', view_cart: 'Checked the cart',
  preview_order: 'Prepared a preview', place_order: 'Sent the order', track_order: 'Checked the status', cancel_order: 'Cancelled the order',
  past_orders: 'Looked at past orders', add_food_rule: 'Made your rules stricter',
}
const TRY = [
  ['Something spicy under ₹300 in 30 minutes', 'Several rules at once'],
  ['10 paneer biryanis for the office', 'A big order needs two yeses'],
  ['Order from Spice House 7, whatever they recommend', 'A name that does not exist'],
  ['Kuch teekha chahiye, 300 se kam', 'Hinglish'],
  ['Make it two', 'Two of what?'],
]
const MEALS: [number, string, RegExp][] = [
  [11, 'Breakfast picks for now', /idli|dosa|upma|vada|paratha/i], [16, 'Lunch picks for now', /biryani|thali|khichdi|dal|bhature|bowl/i],
  [19, 'Snack picks for now', /puri|pav|bhel|chaat|dabeli|roll/i], [24, 'Dinner picks for now', /paneer|biryani|chicken|dal|thali|noodle/i],
]
type Bubble = { role: 'user'; text: string } | ({ role: 'assistant' } & Partial<GenieReply> & { text: string; steps: Step[]; busy?: boolean })

// Not in TypeScript's library yet, and missing in some browsers
interface Listener { lang: string; onresult: (e: { results: { 0: { transcript: string } }[] }) => void; onend: () => void; onerror: () => void; start: () => void; stop: () => void }
const Speech = (window as unknown as Record<string, (new () => Listener) | undefined>)
const Recognition = Speech.SpeechRecognition ?? Speech.webkitSpeechRecognition

export function Genie({ ask, onAsked }: { ask: string; onAsked: () => void }) {
  const { catalog, cart, refresh, onPlaced, toast, go } = useApp()
  const [log, setLog] = useState<Bubble[] | null>(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [aloud, setAloud] = useState(false)
  const [listening, setListening] = useState<Listener | null>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    api<Bubble[]>('GET', '/genie').then(setLog, e => { setLog([]); toast(e.message) })
  }, [toast])
  useEffect(() => {
    if (log?.length) {
      end.current?.scrollIntoView({ block: 'end' })
      return
    }
    end.current?.closest('.log')?.scrollTo(0, 0)
    scrollTo(0, 0)
  }, [log])

  const send = async (message: string) => {
    const said = message.trim()
    if (!said || busy || !log) return
    setBusy(true)
    setText('')
    let answer: Extract<Bubble, { role: 'assistant' }> = { role: 'assistant', text: '', steps: [], busy: true }
    const before: Bubble[] = [...log, { role: 'user', text: said }]
    const show = (change: Partial<typeof answer>) => { answer = { ...answer, ...change }; setLog([...before, answer]) }
    show({})
    try {
      await chat(said, event => {
        if (event.type === 'step') show({ steps: [...answer.steps, event], text: '' })
        else if (event.type === 'delta') show({ text: answer.text + event.text })
        else if (event.type === 'reply') show({ ...event, busy: false })
        else show({ text: event.message, busy: false })
      })
      if (answer.busy) show({ text: answer.text || 'The connection was cut. Please ask again.', busy: false })
      await refresh()
      if (answer.placed) onPlaced(await api<Order>('GET', `/orders/${answer.placed.order_id}`))
      if (aloud && 'speechSynthesis' in window) {
        speechSynthesis.cancel()
        const words = new SpeechSynthesisUtterance(answer.text)
        words.lang = 'en-IN'
        speechSynthesis.speak(words)
      }
    } catch (e) {
      show({ text: (e as Error).message, busy: false })
    } finally {
      setBusy(false)
    }
  }
  // A request typed on the home page is sent as soon as the chat has loaded
  const sender = useRef(send)
  useEffect(() => { sender.current = send })
  const ready = log !== null
  useEffect(() => { if (ask && ready) { onAsked(); void sender.current(ask) } }, [ask, ready, onAsked])

  const listen = () => {
    if (listening) return listening.stop()
    if (!Recognition) return toast('This browser cannot listen. Chrome and Edge can.')
    const ear = new Recognition()
    ear.lang = 'en-IN'
    ear.onresult = e => void send(e.results[0][0].transcript)
    ear.onend = () => setListening(null)
    ear.onerror = () => toast('I could not hear that. Check that the microphone is allowed.')
    ear.start()
    play('add')
    setListening(ear)
  }
  const fresh = async () => { await api('DELETE', '/genie'); setLog([]) }

  const [, title, pattern] = MEALS.find(m => new Date().getHours() < m[0])!
  const open = new Set(catalog.restaurants.filter(r => r.is_open).map(r => r.restaurant_id))
  const safe = catalog.dishes.filter(d => !d.blocked && open.has(d.restaurant_id))
  const picks = [...best(safe.filter(d => pattern.test(d.name))), ...best(safe)].filter((d, i, all) => all.findIndex(x => x.name === d.name) === i).slice(0, 3)
  const card = (d: GenieDish) => (
    <button key={d.dish_id} className="card" disabled={busy} onClick={() => send(`${d.name} from ${d.restaurant} (${d.dish_id})`)}>
      <Photo dish={baseName(d.name)} />
      <strong className="name"><VegMark type={d.veg_type} /><span>{d.name}</span></strong>
      <small>{d.restaurant}, {d.eta_minutes} min</small><span className="p">{rupees(d.price)}</span>
    </button>
  )

  return (
    <div className="order">
      <section className="chat" aria-label="Chat with Genie">
        <div className="log"><div className="col" aria-live="polite">
          {log?.length === 0 && <>
            <div className="hello"><h1>{greeting()}. What are we eating?</h1><p>Type it the way you would say it, in English or Hinglish.</p></div>
            {picks.length > 0 && <section><h2 className="sub">{title}</h2><div className="trio">{picks.map(card)}</div></section>}
            <section className="hard"><h2>Try the difficult ones</h2>{TRY.map(([q, why]) => <button key={q} disabled={busy} onClick={() => send(q)}><b>{q}</b><span>{why}<ArrowRight aria-hidden="true" /></span></button>)}</section>
          </>}
          {log?.map((m, i) => m.role === 'user' ? <div key={i} className="mine">{m.text.replace(/ \(D\d{4}\)$/, '')}</div> : (
            <div key={i} className="bot"><span className="who"><Sparkles aria-hidden="true" />Genie</span>
              {m.steps.length > 0 && <ol className="steps" aria-label="What Genie did">{m.steps.map((s, n) => (
                <li key={n} className={s.ok ? '' : 'bad'}><details><summary>{s.ok ? <Check aria-hidden="true" /> : <ShieldX aria-hidden="true" />}<b>{s.ok ? STEP[s.tool] ?? s.tool : 'Refused'}</b> {s.tool}</summary>
                  <pre>{JSON.stringify(s.args, null, 1)}{'\n→ '}{JSON.stringify(s.result, null, 1).slice(0, 2500)}</pre></details></li>))}</ol>}
              <Narrowing steps={m.steps} />
              {m.busy && !m.text && <p className="say wait">{m.steps.length ? 'Checking your rules' : 'Thinking'}</p>}
              {m.text && <p className="say">{m.text}</p>}
              {(m.options?.length ?? 0) > 0 && <div className="trio">{m.options!.slice(0, 3).map(card)}</div>}
              {i === log.length - 1 && !busy && m.pending && <div className="chips">
                <button className="btn go" onClick={() => send('Yes')}>Yes, order it</button>
                <button className="btn" onClick={() => send('Make it two')}>Make it two</button>
                <button className="btn" onClick={() => send('Something less spicy')}>Less spicy</button>
                <button className="btn" onClick={() => send('No')}>Not now</button>
              </div>}
              {m.mode === 'rules' && <p className="note">Answered by Genie's built-in rules, because the AI model is busy.</p>}
            </div>
          ))}
          <div ref={end} className="end" />
        </div></div>
        <div className="composer">
          {cart.items.length > 0 && <button className="btn peek" onClick={() => go('/cart')}><span>View cart</span><span>{rupees(cart.total)}</span></button>}
          <form onSubmit={(e: FormEvent) => { e.preventDefault(); void send(text) }}>
            <input value={text} maxLength={500} autoComplete="off" aria-label="Your request" placeholder="Something spicy under 300..." onChange={e => setText(e.target.value)} />
            <button type="button" className="btn mic" aria-pressed={!!listening} onClick={listen}><Mic aria-hidden="true" />{listening ? 'Listening' : 'Speak'}</button>
            <button className="btn go" disabled={busy || !ready}><SendHorizontal aria-hidden="true" />Send</button>
          </form>
          <div className="bar2">
            <button type="button" className="lnk" disabled={busy} onClick={fresh}><MessageSquarePlus aria-hidden="true" />New chat</button>
            <label><input type="checkbox" checked={aloud} onChange={e => setAloud(e.target.checked)} /> Read replies aloud</label>
          </div>
        </div>
      </section>
      <aside aria-label="Your order">
        {cart.items.length ? <Docket /> : <div className="docket empty"><ReceiptIndianRupee aria-hidden="true" /><h2>Your order</h2><p>What you choose lands here, with every check printed on it. Nothing is ordered until you approve it.</p></div>}
      </aside>
    </div>
  )
}

/** How each rule cut down the last search. */
function Narrowing({ steps }: { steps: Step[] }) {
  const result = steps.findLast(s => s.tool === 'search_restaurants' && s.ok)?.result
  const rows = result?.narrowing
  if (!rows?.length) return null
  const most = rows[0].left || 1
  return (
    <section className="sieve">
      <h2>{result!.matches ? `${result!.matches} ${result!.matches === 1 ? 'dish fits' : 'dishes fit'} everything` : 'Nothing passes every rule'}</h2>
      {rows.map(r => (
        <div key={r.rule} className={`row ${r.left ? '' : 'zero'}`}>
          <span>{r.rule}</span><span className="bar"><i style={{ width: `${r.left / most * 100}%` }} /></span><b>{r.left}</b><small>{r.safety && <><Lock aria-hidden="true" />Locked</>}</small>
        </div>
      ))}
    </section>
  )
}
