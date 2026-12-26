// Small pieces used on several screens.
import { Clock, Flame, Minus, Plus, Star } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { Dish, Me, Rules } from './api'
import { useApp } from './app-context'
import { Photo } from './photo'
import { DIETS, baseName, nice, plural, rupees, sizeName } from './food'

export function VegMark({ type }: { type: Dish['veg_type'] }) {
  const label = { veg: 'Vegetarian', egg: 'Contains egg', nonveg: 'Non-vegetarian' }[type]
  return <span className={`vm ${type}`} role="img" aria-label={label} />
}

export function Modal({ children, onClose }: { children: ReactNode; onClose: () => void }) {
  const box = useRef<HTMLDialogElement>(null)
  useEffect(() => { if (!box.current?.open) box.current?.showModal() }, [])
  return <dialog ref={box} onClose={onClose}><div className="form">{children}</div></dialog>
}

export function Stepper({ dish }: { dish: { dish_id: string; name: string } }) {
  const { cart, setItem, person } = useApp()
  const [busy, setBusy] = useState(false)
  const count = cart.items.find(line => line.dish_id === dish.dish_id && line.for_person === person)?.quantity ?? 0
  const change = async (quantity: number) => {
    setBusy(true)
    await setItem(dish.dish_id, quantity)
    setBusy(false)
  }
  if (!count) return <button className="add" disabled={busy} aria-label={`Add ${dish.name}`} onClick={() => change(1)}>ADD</button>
  return (
    <span className="add on">
      <button disabled={busy} aria-label={`One less ${dish.name}`} onClick={() => change(count - 1)}><Minus aria-hidden="true" /></button>
      <b>{count}</b>
      <button disabled={busy} aria-label={`One more ${dish.name}`} onClick={() => change(count + 1)}><Plus aria-hidden="true" /></button>
    </span>
  )
}

function Facts({ dish }: { dish: Dish }) {
  return (
    <small className="facts">
      <span className="rate"><Star aria-hidden="true" /> {dish.rating}</span>
      <span><Flame aria-hidden="true" /> Spice {dish.spice_level}/5</span>
      <span><Clock aria-hidden="true" /> {dish.prep_minutes} min</span>
    </small>
  )
}

/** One dish on a menu. `sizes` holds every size of it, cheapest first. */
export function DishRow({ sizes, isOpen, showRestaurant }: { sizes: Dish[]; isOpen: boolean; showRestaurant?: boolean }) {
  const { cart, go, person } = useApp()
  const [choosing, setChoosing] = useState(false)
  const dish = sizes[0], name = baseName(dish.name)
  const added = cart.items.filter(line => line.for_person === person && sizes.some(s => s.dish_id === line.dish_id)).reduce((n, line) => n + line.quantity, 0)
  return (
    <article className={`mi ${dish.blocked ? 'dim' : ''}`}>
      <div>
        <VegMark type={dish.veg_type} />
        <h3>{name}</h3>
        <p className="p">{sizes.length > 1 && 'From '}{rupees(dish.price)}</p>
        <Facts dish={dish} />
        {showRestaurant && <button className="lnk" onClick={() => go(`/shop/${dish.restaurant_id}`)}>{dish.restaurant}</button>}
        {dish.blocked ? <small className="nofit">{dish.blocked}</small>
          : dish.allergens.length > 0 && <small>Contains {dish.allergens.map(nice).join(', ')}</small>}
      </div>
      <div className="pic">
        <Photo dish={name} />
        {!dish.blocked && isOpen && (sizes.length > 1
          ? <><button className={`add ${added ? 'on1' : ''}`} onClick={() => setChoosing(true)}>{added ? `${added} added` : 'ADD'}</button><small>{sizes.length} options</small></>
          : <Stepper dish={dish} />)}
      </div>
      {choosing && (
        <Modal onClose={() => setChoosing(false)}>
          <h2>{name}</h2>
          <div className="opts2">
            {sizes.map(size => (
              <div key={size.dish_id}>
                <span><b>{sizeName(size.name)}</b><small>{rupees(size.price)}</small><Facts dish={size} /></span>
                <Stepper dish={size} />
              </div>
            ))}
          </div>
          <button className="btn go wide" onClick={() => setChoosing(false)}>Done</button>
        </Modal>
      )}
    </article>
  )
}

const CITIES = ['Bengaluru', 'Chennai', 'Delhi', 'Hyderabad', 'Mumbai', 'Pune']
const ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'soy', 'egg', 'shellfish', 'fish']

/** Diet, allergies, city and budget. Used when signing up and on My rules. */
export function RuleFields({ rules, onChange, foodOnly }: { rules: Rules; onChange: (rules: Rules) => void; foodOnly?: boolean }) {
  const all = [...ALLERGENS, ...rules.allergens.filter(a => !ALLERGENS.includes(a))]
  const toggle = (a: string) => onChange({
    ...rules, allergens: rules.allergens.includes(a) ? rules.allergens.filter(x => x !== a) : [...rules.allergens, a],
  })
  return (
    <>
      {!foodOnly && <div className="two">
        <label>City
          <select value={rules.city} onChange={e => onChange({ ...rules, city: e.target.value })}>
            {CITIES.map(city => <option key={city}>{city}</option>)}
          </select>
        </label>
        <label>Usual budget, ₹
          <input type="number" min={50} max={20000} required value={rules.budget || ''} onChange={e => onChange({ ...rules, budget: +e.target.value })} />
        </label>
      </div>}
      <fieldset className="toggles"><legend>Diet</legend>
        {(Object.keys(DIETS) as Me['diet'][]).map(diet => (
          <label key={diet}><input type="radio" name="diet" checked={rules.diet === diet} onChange={() => onChange({ ...rules, diet })} />{DIETS[diet]}</label>
        ))}
      </fieldset>
      <fieldset className="toggles no"><legend>Never serve me</legend>
        {all.map(a => <label key={a}><input type="checkbox" checked={rules.allergens.includes(a)} onChange={() => toggle(a)} />{nice(a)}</label>)}
      </fieldset>
    </>
  )
}

export const items = (n: number) => plural(n, 'item')
