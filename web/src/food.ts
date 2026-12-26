// How food is grouped, named and coloured on screen. No rules here: the server decides what a person may order.
import type { Diet, Dish, Rules, Status } from './api'

export const DIETS: Record<Diet, string> = { veg: 'Vegetarian', jain: 'Jain', eggetarian: 'Eggetarian', nonveg: 'Eats everything' }
export const STAGES: Status[] = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']
export const STATUS_TEXT: Record<Status, string> = {
  PLACED: 'Order placed', ACCEPTED: 'Restaurant accepted', PREPARING: 'Being cooked',
  OUT_FOR_DELIVERY: 'Out for delivery', DELIVERED: 'Delivered', CANCELLED: 'Cancelled',
}
export const TINT: Record<string, string> = {
  'South Indian': '#1f6b45', Chinese: '#8f2a1c', Biryani: '#8f5f0b', 'Street Food': '#a8481c',
  Healthy: '#4b7327', 'North Indian': '#7a3b1e', Seafood: '#1f6a80', Desserts: '#a8466b',
}
/** [label, dishes it covers, dish to draw] */
export const CATEGORIES: [string, RegExp, string][] = [
  ['Dosa', /dosa/i, 'Masala Dosa'], ['Biryani', /biryani/i, 'Hyderabadi Chicken Biryani'], ['Paneer', /paneer/i, 'Kadai Paneer'],
  ['Chicken', /chicken/i, 'Butter Chicken'], ['Noodles', /noodle|manchurian/i, 'Veg Hakka Noodles'], ['Chaat', /puri|bhel|chaat/i, 'Pani Puri'],
  ['Thali', /thali/i, 'Veg Thali'], ['Idli and vada', /idli|medu/i, 'Idli Sambar'], ['Rolls and pav', /roll|pav|dabeli/i, 'Vada Pav'],
  ['Salads', /salad|bowl/i, 'Quinoa Salad'], ['Seafood', /fish|prawn|crab/i, 'Prawn Curry'], ['Rice', /rice|khichdi/i, 'Lemon Rice'],
  ['Sweets', /gulab|rasmalai|custard|brownie|chikki/i, 'Gulab Jamun'],
]
export const MENU_SECTIONS: [string, RegExp][] = [
  ['Sweets', /gulab|rasmalai|custard|brownie|chikki/i], ['Rice and biryani', /biryani|rice|khichdi|upma/i],
  ['Snacks and chaat', /puri|bhel|chaat|pav|dabeli|roll|vada|manchurian|fry/i], ['Dosa and idli', /dosa|idli/i], ['Mains', /./],
]

export const rupees = (n: number) => '₹' + n.toLocaleString('en-IN')
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
export const nice = (allergen: string) => allergen.replaceAll('_', ' ')
/** "Masala Dosa (Large)" is a size of "Masala Dosa". */
export const baseName = (name: string) => name.replace(/ \([^)]*\)$/, '')
export const sizeName = (name: string) => name.match(/\(([^)]*)\)$/)?.[1] ?? 'Standard'
export const ruleText = (r: Rules) => DIETS[r.diet] + (r.allergens.length ? `, never ${r.allergens.map(nice).join(', ')}` : '')

/** Sizes of the same dish at the same restaurant, cheapest first. */
export function groupSizes(dishes: Dish[]): Dish[][] {
  const groups = new Map<string, Dish[]>()
  for (const dish of dishes) {
    const key = dish.restaurant_id + baseName(dish.name)
    groups.set(key, [...(groups.get(key) ?? []), dish])
  }
  return [...groups.values()].map(sizes => sizes.sort((a, b) => a.price - b.price))
}
/** Best rated first, each dish name once. */
export function best(dishes: Dish[]): Dish[] {
  const seen = new Set<string>()
  return [...dishes].sort((a, b) => b.rating - a.rating).filter(d => !seen.has(baseName(d.name)) && seen.add(baseName(d.name)))
}
export const greeting = (hour = new Date().getHours()) => hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
