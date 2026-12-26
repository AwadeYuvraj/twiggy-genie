// Group orders: one link, everyone adds their own dishes, the host approves and pays.
import { Check, Copy, MessageCircle, Share2, Users } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { ApiError, api, type Dish, type Group, type Invite, type Me, type Rules } from './api'
import { AppContext, useApp } from './app-context'
import { STATUS_TEXT, baseName, rupees } from './food'
import { RuleFields, Stepper, VegMark } from './parts'
import { Photo } from './photo'
import { MenuSections } from './Shop'
import { play } from './sound'

/** What a friend sees first. Without a login they only give a name and what they cannot eat. */
export function JoinGroup({ code, me, onJoined }: { code: string; me: Me | null; onJoined: () => Promise<void> }) {
  const [invite, setInvite] = useState<Invite | null>(null)
  const [rules, setRules] = useState<Rules>({ diet: 'veg', allergens: [], city: 'Bengaluru', budget: 500 })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { api<Invite>('GET', `/groups/${code}/invite`).then(setInvite, (e: ApiError) => setError(e.message)) }, [code])

  const join = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const name = String(new FormData(event.currentTarget).get('name') ?? '')
    setBusy(true)
    setError('')
    try {
      if (!me) await api('POST', '/auth/guest', { ...rules, name, city: invite!.city })
      else if (name) await api('PUT', '/me', { name, address: me.address, diet: me.diet, allergens: me.allergens, city: me.city, budget: me.budget })
      await api('POST', `/groups/${code}/join`)
      await onJoined()
    } catch (e) {
      setError((e as ApiError).message)
      setBusy(false)
    }
  }
  if (!invite) return <div className="shop"><div className="panel empty"><Users aria-hidden="true" /><h2>{error ? 'This link does not work' : 'Opening the group order'}</h2><p>{error}</p>{error && <a className="btn go" href="/">Go to Twiggy Genie</a>}</div></div>
  if (invite.ordered) return <div className="shop"><div className="panel empty"><Users aria-hidden="true" /><h2>Already ordered</h2><p>{invite.host} has placed this order.</p></div></div>
  return (
    <div className="shop"><form className="panel form joinbox" onSubmit={join}>
      <h1>{invite.host} is ordering from {invite.restaurant}</h1>
      <p>Add what you want to eat. Your dishes are checked against your own rules, and {invite.host} places the order.</p>
      {(!me || me.name === 'Guest') && <label>Your name<input name="name" required maxLength={30} autoComplete="given-name" /></label>}
      {!me && <RuleFields rules={rules} onChange={setRules} foodOnly />}
      {error && <p className="err" role="alert">{error}</p>}
      <button className="btn go wide" disabled={busy}>{busy ? 'One moment' : me && me.name !== 'Guest' ? `Join as ${me.name}` : 'Join and choose food'}</button>
    </form></div>
  )
}

export function GroupOrder({ code }: { code: string }) {
  const app = useApp()
  const { me, toast, go, reloadCart } = app
  const [group, setGroup] = useState<Group | null>(null)
  const [menu, setMenu] = useState<Dish[]>([])
  const [problem, setProblem] = useState<ApiError | null>(null)
  const [ending, setEnding] = useState(false)

  const load = useCallback(() => api<Group>('GET', `/groups/${code}`).then(
    next => { setProblem(null); setGroup(old => JSON.stringify(old) === JSON.stringify(next) ? old : next) },
    (e: ApiError) => { if (e.code !== 'OFFLINE') setProblem(e) }), [code])
  const joined = !!group
  useEffect(() => {
    void load()
    const timer = setInterval(() => { if (!document.hidden) void load() }, 3000) // friends' dishes appear within 3 seconds
    return () => clearInterval(timer)
  }, [load])
  useEffect(() => { if (joined) api<{ dishes: Dish[] }>('GET', `/groups/${code}/menu`).then(m => setMenu(m.dishes), (e: ApiError) => toast(e.message)) }, [code, joined, toast, me])

  const change = useCallback(async (dish_id: string, quantity: number, person?: string) => {
    try {
      setGroup(await api<Group>('POST', `/groups/${code}/dishes`, { dish_id, quantity, person }))
      if (quantity) play('add')
      await reloadCart()
    } catch (e) { toast((e as ApiError).message) }
  }, [code, reloadCart, toast])
  // The same menu rows and + buttons as everywhere else, but they change my part of the shared cart
  const mine = useMemo(() => group && { ...app, cart: group.cart, person: group.my_name, setItem: change }, [app, group, change])

  if (problem?.code === 'NOT_IN_GROUP') return <JoinGroup code={code} me={me} onJoined={load} />
  if (problem) return <div className="shop"><div className="panel empty"><Users aria-hidden="true" /><h2>This group order is over</h2><p>{problem.message}</p><button className="btn go" onClick={() => go('/')}>Find food</button></div></div>
  if (!group || !mine) return <div className="shop"><div className="bone tall" /></div>

  if (group.status) return (
    <div className="shop"><div className="panel empty"><Check aria-hidden="true" /><h2>{group.status === 'CANCELLED' ? 'The order was cancelled' : `${group.host} placed the order`}</h2>
      <p>{group.restaurant}: {STATUS_TEXT[group.status].toLowerCase()}{group.status !== 'DELIVERED' && group.status !== 'CANCELLED' && `, about ${group.eta_minutes} minutes in all`}.</p>
      <button className="btn go" onClick={() => go(group.is_host ? '/orders' : '/')}>{group.is_host ? 'See my orders' : 'Look around Twiggy'}</button></div></div>
  )

  const people = [{ key: '', name: group.is_host ? 'You' : group.host }, ...group.friends.map(name => ({ key: name, name: name === group.my_name ? `${name} (you)` : name }))]
  const end = async () => {
    setEnding(true)
    try { await api('DELETE', `/groups/${code}`); await reloadCart(); go('/cart') } catch (e) { toast((e as ApiError).message); setEnding(false) }
  }
  return (
    <AppContext value={mine}>
      <div className="shop check">
        <div>
          <div><h1>{group.is_host ? 'Your group order' : `${group.host}'s group order`}</h1><p className="lead">From {group.restaurant}. Everyone's dishes are checked against their own diet and allergies.</p></div>
          {group.is_host && <Share code={code} group={group} />}
          {menu.length ? <MenuSections dishes={menu} isOpen /> : <div className="bone" />}
        </div>
        <div className="docket">
          <h2>{group.restaurant}</h2><p>{group.friends.length ? `${group.friends.length + 1} people in this order` : 'Nobody has joined yet'}</p>
          {people.map(({ key, name }) => {
            const lines = group.cart.items.filter(i => i.for_person === key)
            return (
              <section key={key} className="who2"><h3>{name}<span>{lines.length ? rupees(lines.reduce((n, i) => n + i.line_total, 0)) : 'choosing'}</span></h3>
                <ul className="items">{lines.map(i => (
                  <li key={i.dish_id}><Photo dish={baseName(i.name)} /><span className="name"><VegMark type={i.veg_type} /><b>{i.name}</b></span><b>{rupees(i.line_total)}</b>
                    <span className="qty">{key === group.my_name ? <Stepper dish={i} /> : <><span>{i.quantity} ×</span>{group.is_host && <button className="btn sm" onClick={() => change(i.dish_id, 0, key)}>Take out</button>}</>}</span>
                    {i.problem && <span className="bad">{i.problem}</span>}
                  </li>
                ))}</ul>
              </section>
            )
          })}
          <div className="tot disp"><span>Total</span><span>{rupees(group.cart.total)}</span></div>
          {group.is_host ? <>
            <button className="btn go wide" disabled={!group.cart.items.length} onClick={async () => { await reloadCart(); go('/cart') }}>Check and order</button>
            <button className="btn quiet" disabled={ending} onClick={end}>End the group order</button>
            <p className="note">Ending it takes out your friends' dishes and keeps yours.</p>
          </> : <p className="note">{group.host} approves and pays. You can change your dishes until then.</p>}
        </div>
      </div>
    </AppContext>
  )
}

function Share({ code, group }: { code: string; group: Group }) {
  const { toast } = useApp()
  const link = `${location.origin}/#/group/${code}`
  const words = `Add your food to our ${group.restaurant} order: ${link}`
  const copy = async () => { try { await navigator.clipboard.writeText(link); toast('Link copied') } catch { toast('Copying is blocked here. Select the link and copy it.') } }
  return (
    <section className="panel share"><h2><Users aria-hidden="true" />Invite friends</h2><p>They need no account. Anyone with this link can add dishes.</p>
      <input readOnly value={link} aria-label="Link to this group order" onFocus={e => e.target.select()} />
      <div className="ends">
        <button className="btn go" onClick={copy}><Copy aria-hidden="true" />Copy link</button>
        <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(words)}`} target="_blank" rel="noreferrer"><MessageCircle aria-hidden="true" />WhatsApp</a>
        {'share' in navigator && <button className="btn" onClick={() => navigator.share({ text: words }).catch(() => {})}><Share2 aria-hidden="true" />Share</button>}
      </div>
    </section>
  )
}
