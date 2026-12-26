import { Bike, ChefHat, ClipboardCheck, ClipboardList, House, Store } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { ApiError, api, type Order } from './api'
import { useApp } from './app-context'
import { Photo } from './photo'
import { STAGES, STATUS_TEXT, baseName, plural, rupees } from './food'
import { isMuted, play, setMuted } from './sound'

/** Full-screen moment right after ordering: the lid lifts off the dish that was ordered. */
export function Placed({ order, onDone }: { order: Order; onDone: () => void }) {
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    button.current?.focus()
    const timer = setTimeout(onDone, 5200)
    return () => clearTimeout(timer)
  }, [onDone])
  return (
    <div className="yay" role="dialog" aria-label="Order placed">
      <div className="dome">
        <div className="under"><Photo dish={baseName(order.items[0].name)} /></div>
        <svg className="lid" viewBox="0 0 200 130" aria-hidden="true">
          <linearGradient id="st" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#fbfdfc" /><stop offset=".45" stopColor="#c3cdc9" /><stop offset=".6" stopColor="#eef3f1" /><stop offset="1" stopColor="#9eaba6" /></linearGradient>
          <path d="M12 116C12 54 50 22 100 22s88 32 88 94Z" fill="url(#st)" />
          <path d="M34 104c2-36 22-58 48-64" stroke="#fff" strokeWidth="6" strokeLinecap="round" fill="none" opacity=".8" />
          <rect x="4" y="112" width="192" height="11" rx="5.5" fill="#9eaba6" /><circle cx="100" cy="13" r="10" fill="url(#st)" />
        </svg>
        {[0, 1, 2].map(i => <i key={i} style={{ '--i': i } as React.CSSProperties} />)}
      </div>
      <h1>Order placed</h1>
      <p>{order.restaurant} has your ticket. About {order.eta_minutes} minutes to {order.address}.</p>
      <p className="big">{rupees(order.total)}</p>
      <button ref={button} className="btn go wide" onClick={onDone}>Track my order</button>
    </div>
  )
}

const STAGE_ICONS = [ClipboardCheck, Store, ChefHat, Bike, House]
const ROAD = 'M52 212C52 150 120 168 132 118S232 122 244 176 340 206 356 132 420 66 468 66'
const RIDE_STARTS = 180, RIDE_ENDS = 300 // seconds after ordering, the same clock as app/rules.py

export function Track({ id }: { id: string }) {
  const { latest, setLatest, orderAgain, go, toast } = useApp()
  const [other, setOther] = useState<Order | null>(null) // an older order, opened by its link
  const [missing, setMissing] = useState(false)
  const [muted, mute] = useState(isMuted)
  const order = latest?.order_id === id ? latest : other
  const isLatest = latest?.order_id === id
  useEffect(() => {
    if (!isLatest) api<Order>('GET', `/orders/${id}`).then(setOther, () => setMissing(true))
  }, [id, isLatest])

  if (missing) return <div className="shop"><div className="panel">We could not find that order.</div></div>
  if (!order) return <p className="load">Loading your order</p>
  const keep = (next: Order) => isLatest ? setLatest(next) : setOther(next)
  const stage = STAGES.indexOf(order.status), cancelled = order.status === 'CANCELLED', done = order.status === 'DELIVERED'
  const act = async (path: string, body?: unknown) => {
    try { keep(await api<Order>('POST', `/orders/${id}/${path}`, body)) } catch (e) { toast((e as ApiError).message) }
  }

  return (
    <div className="shop trk">
      <section className="map">{!cancelled && <Map order={order} />}</section>
      <section className="trkt">
        <Arrival order={order} />
        <p className="lead">{cancelled ? 'You will not be charged.' : `${order.restaurant} to ${order.address}`}</p>
        {!cancelled && <ol className="prog" aria-label="Progress">
          {STAGES.map((s, i) => {
            const Icon = STAGE_ICONS[i]
            return <li key={s} className={i <= stage ? 'on' : ''} aria-current={i === stage ? 'step' : undefined}><Icon aria-hidden="true" />{STATUS_TEXT[s]}</li>
          })}
        </ol>}
        {!cancelled && !done && <p className="note">Demo clock: a whole delivery takes 5 minutes, so you can see every step.</p>}
        {done && <div className="panel"><h2>{order.stars ? 'Thanks for rating' : 'How was it?'}</h2>
          <div className="stars" role="group" aria-label="Rate this order">
            {[1, 2, 3, 4, 5].map(n => <button key={n} aria-label={plural(n, 'star')} className={n <= (order.stars ?? 0) ? 'on' : ''} onClick={() => { play('add'); void act('rating', { stars: n }) }}>★</button>)}
          </div></div>}
        <div className="panel"><h2>Your order</h2>
          <ul className="items">{order.items.map(i => <li key={i.for_person + i.dish_id}><Photo dish={baseName(i.name)} /><span>{i.quantity} × {i.name}{i.for_person && ` for ${i.for_person}`}</span><b>{rupees(i.price * i.quantity)}</b></li>)}</ul>
          <div className="tot disp"><span>Total</span><span>{rupees(order.total)}</span></div>
        </div>
        <div className="ends">
          {order.can_cancel && <button className="btn" onClick={() => act('cancel')}>Cancel order</button>}
          {(done || cancelled) && <button className="btn go" onClick={() => orderAgain(order)}>Order this again</button>}
          <button className="btn" onClick={() => go('/')}>Back to food</button>
          <button className="btn" onClick={() => { setMuted(!muted); mute(!muted); play('add') }}>{muted ? 'Turn sound on' : 'Turn sound off'}</button>
        </div>
      </section>
    </div>
  )
}

/** Seconds since the order was placed, by the server's clock, ticking here between updates. */
function useAge(order: Order): number {
  const [seen, setSeen] = useState(() => ({ order, at: Date.now() }))
  const [now, setNow] = useState(Date.now)
  if (seen.order !== order) setSeen({ order, at: Date.now() })
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(timer)
  }, [])
  return order.age_seconds + Math.max(0, now - seen.at) / 1000
}

function Arrival({ order }: { order: Order }) {
  const age = useAge(order)
  if (order.status === 'CANCELLED') return <h1>Order cancelled</h1>
  if (order.status === 'DELIVERED') return <h1>Delivered. Enjoy!</h1>
  return <h1>Arriving in {Math.max(1, Math.ceil(order.eta_minutes * (1 - age / RIDE_ENDS)))} min</h1>
}

function Map({ order }: { order: Order }) {
  const age = useAge(order)
  const road = useRef<SVGPathElement>(null)
  const [spot, setSpot] = useState({ x: 52, y: 212 })
  const part = Math.min(1, Math.max(0, (age - RIDE_STARTS) / (RIDE_ENDS - RIDE_STARTS)))
  useEffect(() => {
    const path = road.current
    if (path) { const { x, y } = path.getPointAtLength(path.getTotalLength() * part); setSpot({ x, y }) }
  }, [part])
  const riding = order.status === 'OUT_FOR_DELIVERY' || order.status === 'DELIVERED'
  return (
    <svg viewBox="0 0 520 270" role="img" aria-label="Map from the restaurant to you">
      <rect width="520" height="270" fill="#d9e3df" />
      {Array.from({ length: 28 }, (_, k) => <rect key={k} x={(k % 7) * 78 - 14} y={Math.floor(k / 7) * 72 - 12} width={56 + k * 7 % 9} height={48 + k * 5 % 8} rx="6" fill={[3, 12, 24].includes(k) ? '#b9d6bd' : '#eaf0ee'} />)}
      <path d={ROAD} fill="none" stroke="#fff" strokeWidth="17" strokeLinecap="round" />
      <path ref={road} d={ROAD} fill="none" stroke="#0b6644" strokeWidth="5" strokeDasharray="2 10" strokeLinecap="round" />
      <g transform="translate(52 212)"><circle r="19" fill="#11241d" /><path d="M-6-8v6q0 3 3 3v7M-6-8v5M-3-8v5M6-8q-4 4-4 8h4v8" stroke="#fff" strokeWidth="2" fill="none" /></g>
      <g transform="translate(468 66)"><circle r="19" fill="#ab2419" /><path d="M-8 0 0-8 8 0M-5-2v9H5v-9" stroke="#fff" strokeWidth="2.4" fill="none" /></g>
      <g id="rider" style={{ transform: `translate(${spot.x}px,${spot.y}px)`, opacity: riding ? 1 : 0 }}>
        <circle r="17" fill="#f5b90f" stroke="#11241d" strokeWidth="3" /><path d="M-9 4h6l5-7h4l2 7M-2-3h-5" stroke="#11241d" strokeWidth="2.4" fill="none" />
        <circle cx="-6" cy="6" r="3" fill="#11241d" /><circle cx="7" cy="6" r="3" fill="#11241d" />
      </g>
    </svg>
  )
}

export function Orders() {
  const { go, orderAgain, latest } = useApp()
  const [orders, setOrders] = useState<Order[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { api<Order[]>('GET', '/orders').then(setOrders, (e: ApiError) => setError(e.message)) }, [latest?.status])
  return (
    <div className="page"><div>
      <div><h1>My orders</h1><p className="lead">Every repeat is checked again against today's rules.</p></div>
      {error && <p className="err">{error}</p>}
      {!orders && !error && <div role="status" aria-label="Loading your orders"><div className="bone" /><div className="bone line" /></div>}
      <div className="list">{orders?.map(o => (
        <section className="panel past" key={o.order_id}>
          <Photo dish={baseName(o.items[0].name)} />
          <div><h2>{o.restaurant}</h2><p>{o.items.map(i => `${i.quantity} × ${i.name}`).join(', ')}</p>
          <p className="ends" style={{ marginTop: 10 }}>
            <b>{rupees(o.total)}</b><span className={`state ${o.status.toLowerCase()}`}>{STATUS_TEXT[o.status]}</span><span className="note">{new Date(o.placed_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</span>
            <button className="btn sm" onClick={() => go(`/track/${o.order_id}`)}>{['DELIVERED', 'CANCELLED'].includes(o.status) ? 'Details' : 'Track'}</button>
            <button className="btn sm" onClick={() => orderAgain(o)}>Order again</button>
          </p></div>
        </section>
      ))}</div>
      {orders?.length === 0 && <section className="panel empty"><ClipboardList aria-hidden="true" /><h2>No orders yet</h2><p>Place one and it will show up here with its status.</p><p style={{ marginTop: 12 }}><button className="btn go" onClick={() => go('/')}>Find food</button></p></section>}
    </div></div>
  )
}
