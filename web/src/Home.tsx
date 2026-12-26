import { ArrowRight, Clock, CloudRain, CloudSun, Flame, IndianRupee, Leaf, MapPin, Mic, Snowflake, Sparkles, Sun, Star, Timer, Users, X } from 'lucide-react'
import { useMemo, useRef, useState } from 'react'
import type { Dish, Restaurant } from './api'
import { useApp } from './app-context'
import { Photo } from './photo'
import { useEar } from './voice'
import { CATEGORIES, baseName, best, greeting, groupSizes, rupees, suggest } from './food'
import { DishRow } from './parts'

const QUICK = [['veg', 'Pure veg', Leaf], ['top', 'Rated 4.2+', Star], ['fast', 'Under 30 min', Timer], ['cheap', 'Dishes under ₹200', IndianRupee]] as const
const ASKS = [['Something spicy under ₹300 in 30 minutes', 'Spicy, under ₹300', Flame], ['10 veg thalis for the office', 'Office lunch for 10', Users]] as const
type Quick = (typeof QUICK)[number][0]
const SKY = { rain: CloudRain, hot: Sun, cold: Snowflake, mild: CloudSun }
const SORTS = { best: 'Best for you', rating: 'Rating', time: 'Fastest', price: 'Lowest price' }
interface Place { r: Restaurant; all: Dish[]; safe: Dish[]; show: Dish[] }

export function Home({ search, onSearch, onAsk }: { search: string; onSearch: (text: string) => void; onAsk: (text: string, spoken?: boolean) => void }) {
  const { me, catalog, latest, orderAgain, go, weather, toast } = useApp()
  const ear = useEar(text => onAsk(text, true), toast)
  const [category, setCategory] = useState<string | null>(null)
  const [quick, setQuick] = useState<Quick[]>([])
  const [sort, setSort] = useState<keyof typeof SORTS>('best')
  const [wish, setWish] = useState('')
  const list = useRef<HTMLElement>(null)

  const places = useMemo<Place[]>(() => catalog.restaurants.map(r => {
    const all = catalog.dishes.filter(d => d.restaurant_id === r.restaurant_id)
    return { r, all, safe: all.filter(d => !d.blocked), show: [] }
  }), [catalog])
  const text = search.trim().toLowerCase()
  const wanted = CATEGORIES.find(c => c[0] === category)
  const lowest = (p: Place) => Math.min(...(p.safe.length ? p.safe : p.all).map(d => d.price))

  let shown = places
  if (wanted) shown = shown.map(p => ({ ...p, show: best(p.safe.filter(d => wanted[1].test(d.name))) })).filter(p => p.show.length)
  if (quick.includes('veg')) shown = shown.filter(p => p.all.every(d => d.veg_type === 'veg'))
  if (quick.includes('top')) shown = shown.filter(p => p.r.rating >= 4.2)
  if (quick.includes('fast')) shown = shown.filter(p => p.safe.some(d => d.eta_minutes <= 30))
  if (quick.includes('cheap')) shown = shown.filter(p => p.safe.some(d => d.price <= 200))
  if (text) shown = shown.filter(p => `${p.r.name} ${p.r.cuisine}`.toLowerCase().includes(text))
  const rank = (p: Place) => ({
    best: -p.r.dishes_that_fit / p.r.dishes_total - p.r.rating, rating: -p.r.rating,
    time: p.r.fastest_eta_minutes ?? 999, price: lowest(p),
  })[sort]
  shown = [...shown].sort((a, b) => Number(b.r.is_open) - Number(a.r.is_open) || rank(a) - rank(b))

  const open = new Set(places.filter(p => p.r.is_open).map(p => p.r.restaurant_id))
  const now = suggest(places.flatMap(p => p.r.is_open ? p.safe : []), weather, 4)
  const Sky = SKY[weather?.kind ?? 'mild']
  const dishes = text ? groupSizes(catalog.dishes.filter(d => open.has(d.restaurant_id) && d.name.toLowerCase().includes(text)))
    .sort((a, b) => Number(!!a[0].blocked) - Number(!!b[0].blocked) || b[0].rating - a[0].rating).slice(0, 6) : []
  const categories = CATEGORIES.filter(c => places.some(p => p.r.is_open && p.safe.some(d => c[1].test(d.name))))
  const names = new Set(places.flatMap(p => p.r.is_open ? p.safe : []).map(d => baseName(d.name)))
  // Neighbouring cards should not all show the same dish, so each takes its best one that is not on show yet
  const used = new Set<string>()
  const covers = shown.map(p => {
    const dishes = p.show.length ? p.show : best(p.safe.length ? p.safe : p.all)
    const name = baseName((dishes.find(d => !used.has(baseName(d.name))) ?? dishes[0]).name)
    used.add(name)
    return name
  })
  const filtered = category || text || quick.length

  return (
    <div className="shop">
      {!text && <section className="ask">
        <div><h1>{greeting()}, {me.name.split(' ')[0]}.</h1><p>Tell Genie what you feel like. It checks every dish against your rules.</p>
          <form onSubmit={e => { e.preventDefault(); onAsk(wish) }}>
            <input value={wish} maxLength={500} required aria-label="Ask Genie" placeholder="Something spicy under 300 in 30 minutes" onChange={e => setWish(e.target.value)} />
            <button type="button" className="btn mic" aria-pressed={ear.listening} onClick={ear.toggle}><Mic aria-hidden="true" />{ear.listening ? 'Listening' : 'Speak'}</button>
            <button className="btn go"><Sparkles aria-hidden="true" />Ask Genie</button>
          </form>
          <div className="tries">{ASKS.map(([ask, label, Icon]) => <button key={label} onClick={() => onAsk(ask)}><Icon aria-hidden="true" />{label}</button>)}</div>
        </div>
        <div className="askart"><Photo dish="Veg Thali" large /><Photo dish="Masala Dosa" /></div>
      </section>}
      {!text && latest && <section><h2>Order again</h2><div className="again">
        <button onClick={() => orderAgain(latest)}>
          <Photo dish={baseName(latest.items[0].name)} />
          <span><strong>{latest.restaurant}</strong><small>{latest.items.map(i => `${i.quantity} × ${i.name}`).join(', ')}</small></span><ArrowRight aria-hidden="true" />
        </button>
      </div></section>}
      {!text && now.dishes.length > 0 && <section><h2>{now.title}{weather && <span className="sky"><Sky aria-hidden="true" />{weather.degrees}° in {me.city}</span>}</h2>
        <div className="items2 picks">{now.dishes.map(d => <DishRow key={d.dish_id} sizes={[d]} isOpen showRestaurant />)}</div></section>}
      {!text && <section><h2>What do you feel like?</h2><div className="cats">
        {categories.map(([name, covers, usual]) => (
          <button key={name} aria-pressed={category === name} onClick={() => {
            setCategory(category === name ? null : name)
            list.current?.scrollIntoView({ behavior: 'smooth' })
          }}><Photo dish={names.has(usual) ? usual : [...names].find(n => covers.test(n))!} /><span>{name}</span></button>
        ))}
      </div></section>}
      <section id="list" ref={list}>
        {dishes.length > 0 && <><h2>Dishes</h2><div className="items2">{dishes.map(sizes => <DishRow key={sizes[0].dish_id} sizes={sizes} isOpen showRestaurant />)}</div></>}
        <h2>{text ? 'Restaurants' : category ? `${category} near you` : `Restaurants in ${me.city}`}</h2>
        <div className="flt">
          <label>Sort<select value={sort} onChange={e => setSort(e.target.value as keyof typeof SORTS)}>
            {Object.entries(SORTS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>
          {QUICK.map(([key, label, Icon]) => (
            <button key={key} aria-pressed={quick.includes(key)} onClick={() => setQuick(quick.includes(key) ? quick.filter(q => q !== key) : [...quick, key])}><Icon aria-hidden="true" />{label}</button>
          ))}
          {filtered ? <button className="clr" onClick={() => { setCategory(null); setQuick([]); onSearch('') }}><X aria-hidden="true" />Clear all</button> : null}
        </div>
        {shown.length ? <div className="grid">{shown.map((p, i) => <Card key={p.r.restaurant_id} place={p} cover={covers[i]} from={lowest(p)} onOpen={() => go(`/shop/${p.r.restaurant_id}`)} />)}</div>
          : <div className="panel">{dishes.length ? 'No restaurant has that name.' : 'No restaurant matches all of that. Clear a filter to see more.'}</div>}
      </section>
      <footer className="foot"><span>A demo. No real food is delivered and no money is taken.</span><a href="/assets/food/credits.html">Photo credits</a></footer>
    </div>
  )
}

function Card({ place: { r, all, safe, show }, cover, from, onOpen }: { place: Place; cover: string; from: number; onOpen: () => void }) {
  const times = all.map(d => d.eta_minutes)
  return (
    <button className={`rc ${r.is_open ? '' : 'shutd'}`} onClick={onOpen}>
      <span className="ban">
        <Photo dish={cover} large />
        <b>{!r.is_open ? 'Closed now' : show.length ? `${baseName(show[0].name)} from ${rupees(Math.min(...show.map(d => d.price)))}` : `From ${rupees(from)}`}</b>
      </span>
      <span className="rn"><strong>{r.name}</strong><span className="rate"><Star aria-hidden="true" /> {r.rating}</span></span>
      <small>{r.cuisine}</small>
      <small className="facts"><span><Clock aria-hidden="true" /> {Math.min(...times)}–{Math.max(...times)} min</span><span><MapPin aria-hidden="true" /> {r.distance_km} km</span></small>
      <small className={safe.length ? 'fit' : 'nofit'}>{safe.length ? `${safe.length} of ${all.length} dishes fit you` : 'Nothing here fits your rules'}</small>
    </button>
  )
}
