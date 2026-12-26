import { ArrowLeft, Clock, MapPin, ShieldCheck, Star } from 'lucide-react'
import { useState } from 'react'
import { useApp } from './app-context'
import { Photo } from './photo'
import { MENU_SECTIONS, baseName, best, groupSizes } from './food'
import { DishRow } from './parts'

export function Shop({ id }: { id: string }) {
  const { catalog, go } = useApp()
  const [mine, setMine] = useState(false)
  const r = catalog.restaurants.find(x => x.restaurant_id === id)
  if (!r) return <div className="shop"><div className="panel">This restaurant is not in your city. <button className="lnk" onClick={() => go('/')}>See restaurants near you</button></div></div>

  const all = catalog.dishes.filter(d => d.restaurant_id === id), safe = all.filter(d => !d.blocked)
  const times = all.map(d => d.eta_minutes)
  // Dishes you can eat come first, both inside a section and between sections
  const left = new Set(groupSizes(mine ? safe : all).sort((a, b) => Number(!!a[0].blocked) - Number(!!b[0].blocked)))
  const sections = MENU_SECTIONS.map(([name, covers]) => {
    const dishes = [...left].filter(sizes => covers.test(sizes[0].name))
    dishes.forEach(sizes => left.delete(sizes))
    return { name, dishes, fits: dishes.filter(sizes => !sizes[0].blocked).length }
  }).filter(s => s.dishes.length).sort((a, b) => b.fits - a.fits)

  return (
    <div className="shop narrow">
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
        <span className="note">{safe.length} of {all.length} dishes fit</span>
      </div>
      {sections.length ? sections.map(s => (
        <section key={s.name}><h2>{s.name}</h2><div className="items2">{s.dishes.map(sizes => <DishRow key={sizes[0].dish_id} sizes={sizes} isOpen={r.is_open} />)}</div></section>
      )) : <div className="panel">Nothing here fits your rules.</div>}
    </div>
  )
}
