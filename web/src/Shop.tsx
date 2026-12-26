import { ArrowLeft, Clock, MapPin, ShieldCheck, Star, Users } from 'lucide-react'
import { useState } from 'react'
import { ApiError, api, type Dish, type Group } from './api'
import { useApp } from './app-context'
import { Photo } from './photo'
import { MENU_SECTIONS, baseName, best, groupSizes } from './food'
import { DishRow } from './parts'

/** Dishes under headings. What this person can eat comes first, both inside a section and between sections. */
export function MenuSections({ dishes, isOpen }: { dishes: Dish[]; isOpen: boolean }) {
  const left = new Set(groupSizes(dishes).sort((a, b) => Number(!!a[0].blocked) - Number(!!b[0].blocked)))
  const sections = MENU_SECTIONS.map(([name, covers]) => {
    const found = [...left].filter(sizes => covers.test(sizes[0].name))
    found.forEach(sizes => left.delete(sizes))
    return { name, found, fits: found.filter(sizes => !sizes[0].blocked).length }
  }).filter(s => s.found.length).sort((a, b) => b.fits - a.fits)
  if (!sections.length) return <div className="panel">Nothing here fits your rules.</div>
  return sections.map(s => (
    <section key={s.name}><h2>{s.name}</h2><div className="items2">{s.found.map(sizes => <DishRow key={sizes[0].dish_id} sizes={sizes} isOpen={isOpen} />)}</div></section>
  ))
}

export function Shop({ id }: { id: string }) {
  const { catalog, cart, go, toast, needAccount, reloadCart } = useApp()
  const [mine, setMine] = useState(false)
  const r = catalog.restaurants.find(x => x.restaurant_id === id)
  if (!r) return <div className="shop"><div className="panel">This restaurant is not in your city. <button className="lnk" onClick={() => go('/')}>See restaurants near you</button></div></div>

  const all = catalog.dishes.filter(d => d.restaurant_id === id), safe = all.filter(d => !d.blocked)
  const times = all.map(d => d.eta_minutes)
  const together = async () => {
    try {
      const { code } = await api<Group>('POST', '/groups', { restaurant_id: id })
      await reloadCart()
      go(`/group/${code}`)
    } catch (e) { if ((e as ApiError).code === 'ACCOUNT_REQUIRED') needAccount(); else toast((e as ApiError).message) }
  }

  return (
    <div className="shop">
      <button className="lnk" onClick={() => go('/')}><ArrowLeft aria-hidden="true" />Back to restaurants</button>
      <header className="rh">
        <Photo dish={baseName(best(safe.length ? safe : all)[0].name)} large />
        <div>
          <h1>{r.name}</h1>
          <p>{r.cuisine}. {r.is_open ? 'Open now' : <b>Closed now. You can look, but not order.</b>}</p>
          <p className="facts">
            <span className="rate"><Star aria-hidden="true" /> {r.rating}</span>
            <span><Clock aria-hidden="true" /> {Math.min(...times)}–{Math.max(...times)} min</span>
            <span><MapPin aria-hidden="true" /> {r.distance_km} km</span>
          </p>
        </div>
      </header>
      <div className="flt">
        <button aria-pressed={mine} onClick={() => setMine(!mine)}><ShieldCheck aria-hidden="true" />Only what I can eat</button>
        {r.is_open && <button onClick={together}><Users aria-hidden="true" />{cart.group_code && cart.restaurant_id === id ? 'Open the group order' : 'Order with friends'}</button>}
        <span className="note">{safe.length} of {all.length} dishes fit</span>
      </div>
      <MenuSections dishes={mine ? safe : all} isOpen={r.is_open} />
    </div>
  )
}
