import { Bot, ClipboardList, LogOut, MapPin, Plug, Search, ShieldCheck, ShoppingBag, UserPlus, UtensilsCrossed } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ApiError, api, type Cart, type Catalog, type Me, type Order, type Weather } from './api'
import { Connect, MyRules } from './Account'
import { AppContext, type AppState } from './app-context'
import { AccountGate, Auth } from './Auth'
import { Checkout } from './Checkout'
import { DIETS, STATUS_TEXT, nice, rupees } from './food'
import { Genie } from './Genie'
import { GroupOrder, JoinGroup } from './Group'
import { Home } from './Home'
import { Orders, Placed, Track } from './Orders'
import { Modal, items } from './parts'
import { Shop } from './Shop'
import { play } from './sound'

interface Data { me: Me; catalog: Catalog; cart: Cart }
const NAV = [['/', 'Food', UtensilsCrossed], ['/genie', 'Genie', Bot], ['/orders', 'Orders', ClipboardList], ['/connect', 'Connect', Plug], ['/rules', 'My rules', ShieldCheck]] as const
const isLive = (order: Order | null) => !!order && !['DELIVERED', 'CANCELLED'].includes(order.status)
const readPath = () => location.hash.slice(1) || '/'
const go = (path: string) => { location.hash = path }

export default function App() {
  const [data, setData] = useState<Data | null | 'signed-out'>(null)
  const [latest, setLatest] = useState<Order | null>(null)
  const [path, setPath] = useState(readPath)
  const [search, setSearch] = useState('')
  const [ask, setAsk] = useState<{ text: string; spoken?: boolean } | null>(null) // typed on the home page, sent by the Genie page
  const [message, setMessage] = useState('')
  const [placed, setPlaced] = useState<Order | null>(null)
  const [swap, setSwap] = useState<string | null>(null) // dish waiting for "start a new cart?"
  const [failed, setFailed] = useState('')
  const [weather, setWeather] = useState<Weather | null>(null)
  const [gate, setGate] = useState(false) // a guest wants to order
  const [leaving, setLeaving] = useState(false) // a guest is asked first, because logging out ends the demo

  const load = useCallback(async () => {
    setFailed('')
    try {
      const me = await api<Me>('GET', '/me') // alone first: when signed out, only one request fails
      const [catalog, cart, orders] = await Promise.all([
        api<Catalog>('GET', '/catalog'), api<Cart>('GET', '/cart'), api<Order[]>('GET', '/orders'),
      ])
      setData({ me, catalog, cart })
      setLatest(orders[0] ?? null)
      api<Weather | null>('GET', '/weather').then(setWeather, () => {}) // a nice extra, so nothing waits for it
    } catch (e) {
      if ((e as ApiError).code === '401') setData('signed-out')
      else setFailed((e as ApiError).message)
    }
  }, [])
  useEffect(() => { void load() }, [load])
  useEffect(() => {
    const changed = () => { setPath(readPath()); scrollTo(0, 0) }
    addEventListener('hashchange', changed)
    return () => removeEventListener('hashchange', changed)
  }, [])
  useEffect(() => {
    if (!message) return
    const timer = setTimeout(() => setMessage(''), 3000)
    return () => clearTimeout(timer)
  }, [message])

  // Live tracking: the server sends the order each time its status changes, and the browser reconnects by itself
  const liveId = isLive(latest) ? latest!.order_id : null
  useEffect(() => {
    if (!liveId) return
    const events = new EventSource(`/api/v1/orders/${liveId}/events`)
    events.onmessage = event => setLatest(JSON.parse(event.data) as Order)
    return () => events.close()
  }, [liveId])
  // A sound and a message when the status of the same order moves on
  const last = useRef<Order | null>(null)
  useEffect(() => {
    const before = last.current
    last.current = latest
    if (!latest || before?.order_id !== latest.order_id || before.status === latest.status) return
    play(latest.status === 'CANCELLED' ? 'off' : latest.status === 'DELIVERED' ? 'home' : 'step')
    if (!readPath().startsWith('/track')) setMessage(`${STATUS_TEXT[latest.status]}, ${latest.restaurant}`)
  }, [latest])

  const setCart = (cart: Cart) => setData(old => old && old !== 'signed-out' ? { ...old, cart } : old)
  const setItem = useCallback(async (dish_id: string, quantity: number, replace_cart = false) => {
    try {
      setCart(await api<Cart>('POST', '/cart', { dish_id, quantity, set_quantity: true, replace_cart }))
      if (quantity) play('add')
    } catch (e) {
      const refusal = e as ApiError
      if (refusal.code === 'OTHER_RESTAURANT') setSwap(dish_id)
      else setMessage(refusal.message)
    }
  }, [])
  const reloadCart = useCallback(async () => {
    const cart = await api<Cart>('GET', '/cart')
    setData(old => old && old !== 'signed-out' && JSON.stringify(old.cart) !== JSON.stringify(cart) ? { ...old, cart } : old)
  }, [])
  // While a group order is open, friends change the cart too
  const groupOpen = !!data && data !== 'signed-out' && !!data.cart.group_code
  useEffect(() => {
    if (!groupOpen) return
    const timer = setInterval(() => { if (!document.hidden) reloadCart().catch(() => {}) }, 4000)
    return () => clearInterval(timer)
  }, [groupOpen, reloadCart])
  const needAccount = useCallback(() => setGate(true), [])
  const signedIn = data && data !== 'signed-out' ? data : null
  const state = useMemo<AppState | null>(() => signedIn && {
    ...signedIn, person: '', weather, needAccount, reloadCart, latest, setLatest, go, toast: setMessage, setItem, refresh: load,
    orderAgain: async order => {
      try {
        let cart = signedIn.cart
        for (const [i, line] of order.items.filter(line => !line.for_person).entries()) { // friends' dishes had friends' rules
          cart = await api<Cart>('POST', '/cart', { dish_id: line.dish_id, quantity: line.quantity, set_quantity: true, replace_cart: i === 0 })
        }
        setCart(cart)
        play('add')
        go('/cart')
      } catch (e) {
        setMessage((e as ApiError).message)
        setCart(await api<Cart>('GET', '/cart'))
      }
    },
    onPlaced: order => {
      play('placed')
      setLatest(order)
      setPlaced(order)
      setCart({ restaurant_id: null, restaurant: null, items: [], total: 0, max_total: null, group_code: null })
    },
    saveMe: async me => {
      const { name, address, diet, allergens, city, budget } = me
      await api('PUT', '/me', { name, address, diet, allergens, city, budget })
      await load()
    },
    logOut: async (sure = false) => {
      if (!signedIn.me.email && !sure) return setLeaving(true)
      setLeaving(false)
      try { await api('POST', '/auth/logout') } catch (e) { return setMessage((e as ApiError).message) }
      setSearch('')
      setLatest(null)
      setData('signed-out')
      go('/')
    },
  }, [signedIn, latest, setItem, load, weather, needAccount, reloadCart])
  const asked = useCallback(() => setAsk(null), [])
  const showTracking = useCallback(() => {
    setPlaced(null)
    if (last.current) go(`/track/${last.current.order_id}`)
  }, [])

  if (failed && !state) return <div className="load"><p>{failed}</p><button className="btn go" onClick={load}>Try again</button></div>
  if (!data) return <Loading />
  const [, page, id] = path.split('/')
  if (!state && page === 'group') return <><div className="top"><span className="mark">twiggy <b>genie</b></span></div><JoinGroup code={id} me={null} onJoined={load} /></>
  if (!state) return <Auth onDone={async () => { await load(); scrollTo(0, 0) }} />

  const { me, cart, catalog } = state
  const count = cart.items.reduce((n, line) => n + line.quantity, 0)
  const section = page === 'track' ? '/orders' : ['genie', 'orders', 'connect', 'rules'].includes(page) ? '/' + page : '/'
  const swapDish = swap && catalog.dishes.find(d => d.dish_id === swap)

  return (
    <AppContext value={state}>
      <div className="app">
        <header className="top">
          <button className="mark" aria-label="Twiggy Genie home" onClick={() => { setSearch(''); go('/') }}>twiggy <b>genie</b></button>
          <button className="loc" onClick={() => go('/rules')}><strong><MapPin aria-hidden="true" />{me.city}</strong>{DIETS[me.diet]}{me.allergens.length > 0 && <>, <em>never {me.allergens.map(nice).join(', ')}</em></>}</button>
          <span className="seek"><Search aria-hidden="true" /><input className="find" type="search" aria-label="Search dishes and restaurants" placeholder="Search dosa, biryani, a restaurant"
            value={search} onChange={e => { setSearch(e.target.value); if (section !== '/' || page) go('/') }} /></span>
          <nav aria-label="Main">{NAV.map(([to, label, Icon]) => <button key={to} className={`n-${label.toLowerCase().replace(' ', '-')}`} aria-current={section === to ? 'page' : undefined} onClick={() => go(to)}><Icon aria-hidden="true" />{label}</button>)}</nav>
          <button className="btn go cartb" onClick={() => go('/cart')}><ShoppingBag aria-hidden="true" />Cart{count > 0 && <b key={count}>{count}</b>}</button>
          {!me.email && <button className="btn join" onClick={needAccount}><UserPlus aria-hidden="true" />Sign up</button>}
          <button className="btn out" title={me.email ? `Signed in as ${me.email}` : 'You are using the demo'} onClick={() => state.logOut()}><LogOut aria-hidden="true" /><span>Log out</span></button>
        </header>
        <main>
          {page === 'shop' ? <Shop key={id} id={id} /> : page === 'group' ? <GroupOrder key={id} code={id} /> : page === 'cart' ? <Checkout /> : page === 'track' ? <Track key={id} id={id} />
            : page === 'orders' ? <Orders /> : page === 'connect' ? <Connect /> : page === 'rules' ? <MyRules />
            : page === 'genie' ? <Genie key={me.email ?? 'guest'} ask={ask} onAsked={asked} /> : <Home search={search} onSearch={setSearch} onAsk={(text, spoken) => { setAsk({ text, spoken }); go('/genie') }} />}
        </main>
        {page !== 'genie' && <div id="float">
          {isLive(latest) && page !== 'track' && <button onClick={() => go(`/track/${latest!.order_id}`)}><span><b>{STATUS_TEXT[latest!.status]}</b> {latest!.restaurant}</span><b>Track</b></button>}
          {count > 0 && !['cart', 'track', 'group'].includes(page) && <button className="g" onClick={() => go('/cart')}><span><b>{items(count)}</b> from {cart.restaurant}</span><b>View cart, {rupees(cart.total)}</b></button>}
        </div>}
      </div>
      {swapDish && <Modal onClose={() => setSwap(null)}>
        <h2>Start a new cart?</h2><p>Your cart has dishes from {cart.restaurant}. A cart holds one restaurant.</p>
        <button className="btn go wide" onClick={() => { void setItem(swapDish.dish_id, 1, true); setSwap(null) }}>Yes, start with {swapDish.restaurant}</button>
        <button className="btn quiet" onClick={() => setSwap(null)}>Keep my cart</button>
      </Modal>}
      {gate && <Modal onClose={() => setGate(false)}>
        <AccountGate me={me} onDone={async () => { await load(); setGate(false); setMessage('You are logged in. Your cart is ready.') }} />
      </Modal>}
      {leaving && <Modal onClose={() => setLeaving(false)}>
        <h2>Log out of the demo?</h2><p>This guest account has no password, so its cart and orders cannot be opened again.</p>
        <button className="btn go wide" onClick={() => state.logOut(true)}>Yes, log out</button>
        <button className="btn quiet" onClick={() => setLeaving(false)}>Stay</button>
      </Modal>}
      {placed && <Placed order={placed} onDone={showTracking} />}
      <div id="toast" role="status" className={message ? 'on' : ''}>{message}</div>
    </AppContext>
  )
}

/** The shape of the page while the menu loads. */
function Loading() {
  return (
    <div role="status" aria-label="Loading Twiggy Genie">
      <div className="top"><span className="mark">twiggy <b>genie</b></span></div>
      <div className="shop"><div className="bone tall" /><div className="grid">{[1, 2, 3, 4, 5, 6].map(n => <div key={n}><div className="bone" /><div className="bone line" /></div>)}</div></div>
    </div>
  )
}
