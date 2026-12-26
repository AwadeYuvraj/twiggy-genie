import { Clock, MapPin, ShoppingBag, Users } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { ApiError, api, type Order, type Preview } from './api'
import { useApp } from './app-context'
import { Photo } from './photo'
import { baseName, best, ruleText, rupees } from './food'
import { DishRow, Stepper, VegMark } from './parts'
import { play } from './sound'

export function Checkout() {
  const { me, catalog, cart, go } = useApp()
  if (!cart.items.length) return <div className="shop"><div className="panel empty"><ShoppingBag aria-hidden="true" /><h2>Your cart is empty</h2><p>Pick a dish, or tell Genie what you feel like.</p><button className="btn go" onClick={() => go('/')}>Find food</button></div></div>

  const inCart = new Set(cart.items.map(line => baseName(line.name)))
  const isOpen = catalog.restaurants.find(r => r.restaurant_id === cart.restaurant_id)?.is_open ?? false
  const ideas = isOpen ? best(catalog.dishes.filter(d => d.restaurant_id === cart.restaurant_id && !d.blocked && !inCart.has(baseName(d.name)))).slice(0, 4) : []

  return (
    <div className="shop check">
      <div>
        <button className="lnk" onClick={() => go(`/shop/${cart.restaurant_id}`)}>Add more from {cart.restaurant}</button>
        <h1>Check your order</h1>
        {cart.group_code && <section className="panel"><h2><Users aria-hidden="true" />Group order is open</h2><p>Friends can still add dishes. If they do, you will see the change before you order.</p><button className="lnk" onClick={() => go(`/group/${cart.group_code}`)}>Open the group order</button></section>}
        <section className="panel"><h2><MapPin aria-hidden="true" />Deliver to</h2><p>{me.address}, {me.city}</p><button className="lnk" onClick={() => go('/rules')}>Change address or rules</button></section>
        {ideas.length > 0 && <section><h2>Goes well with it</h2><div className="items2">{ideas.map(d => <DishRow key={d.dish_id} sizes={[d]} isOpen />)}</div></section>}
      </div>
      <Docket />
    </div>
  )
}

/** The bill with every check on it. Approving it is the only way to order from the website. */
export function Docket() {
  const { me, cart, onPlaced, needAccount, reloadCart, toast } = useApp()
  const [preview, setPreview] = useState<Preview | null>(null)
  const [secondId, setSecondId] = useState<string | null>(null) // set after the first yes above ₹2,000
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [now, setNow] = useState(Date.now)

  const load = useCallback(async () => {
    setSecondId(null)
    setError('')
    try {
      setPreview(await api<Preview>('POST', '/orders/preview'))
    } catch (e) {
      setPreview(null)
      setError((e as ApiError).message)
    }
  }, [])
  // The server cancels a confirmation when the cart changes, so ask for a new one each time it does
  useEffect(() => { if (cart.items.length) void load() }, [cart, load])
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])

  const secondsLeft = preview ? Math.max(0, Math.round((Date.parse(preview.expires_at) - now) / 1000)) : 0
  const takeOut = async (dish_id: string, person: string) => {
    try { await api('POST', `/groups/${cart.group_code}/dishes`, { dish_id, quantity: 0, person }); await reloadCart() } catch (e) { toast((e as ApiError).message) }
  }
  const approve = async () => {
    if (!me.email) return needAccount()
    if (!preview || !secondsLeft) return load()
    setBusy(true)
    setError('')
    try {
      onPlaced(await api<Order>('POST', '/orders', { confirmation_id: secondId ?? preview.confirmation_id }))
    } catch (e) {
      const refusal = e as ApiError
      if (refusal.code === 'HIGH_VALUE_CONFIRMATION_REQUIRED') {
        setSecondId(String(refusal.details.confirmation_id))
        play('off')
      } else {
        setPreview(null)
        setError(refusal.message)
        void reloadCart() // a friend may have changed the group order
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="docket">
      <h2>{cart.restaurant}</h2>
      <p>{preview ? `About ${preview.eta_minutes} min to ${preview.address}` : 'Checking your order'}</p>
      <ul className="items">
        {cart.items.map(line => (
          <li key={line.for_person + line.dish_id}>
            <Photo dish={baseName(line.name)} />
            <span className="name"><VegMark type={line.veg_type} /><b>{line.name}</b></span><b>{rupees(line.line_total)}</b>
            <span className="qty">{line.for_person ? <><span>{line.quantity} × for {line.for_person}</span><button className="btn sm" onClick={() => takeOut(line.dish_id, line.for_person)}>Take out</button></> : <Stepper dish={line} />}<span>{rupees(line.price)} each</span></span>
            {line.problem && <span className="bad">{line.problem}</span>}
          </li>
        ))}
      </ul>
      <div className="tot disp"><span>Total</span><span>{rupees(cart.total)}</span></div>
      {preview && <ul className="checks">
        <li>{me.diet === 'nonveg' && !me.allergens.length ? 'No food rules set' : ruleText(me)}</li>
        <li>Kitchen is open</li>
        {preview.over_usual_budget ? <li className="w">Over your usual {rupees(me.budget)}</li> : <li>Within your usual {rupees(me.budget)}</li>}
      </ul>}
      {secondId && <div className="hold" role="alert">This is {rupees(cart.total)}, above ₹2,000. One yes is not enough, so please confirm again.</div>}
      {error && <p className="err" role="alert">{error}</p>}
      <button className="btn go wide" disabled={busy || (!preview && !error)} onClick={approve}>
        {!me.email ? `Log in to order, ${rupees(cart.total)}` : !preview || !secondsLeft ? 'Check again' : secondId ? `Yes, spend ${rupees(cart.total)}` : `Approve and order, ${rupees(cart.total)}`}
      </button>
      {preview && <>
        <div className="life"><i style={{ width: `${secondsLeft / 3}%` }} /></div>
        <p className="note"><Clock aria-hidden="true" /> {secondsLeft ? `This approval lasts ${Math.floor(secondsLeft / 60)}:${String(secondsLeft % 60).padStart(2, '0')}. Any change cancels it.` : 'This approval expired.'}</p>
      </>}
    </div>
  )
}
