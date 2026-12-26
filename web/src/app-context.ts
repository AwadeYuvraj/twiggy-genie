import { createContext, use } from 'react'
import type { Cart, Catalog, Me, Order, Weather } from './api'

export interface AppState {
  me: Me
  catalog: Catalog
  cart: Cart
  /** Whose lines the + and − buttons change: empty for me, or my name in a friend's group order. */
  person: string
  weather: Weather | null
  /** The latest order, kept up to date live until it is delivered. */
  latest: Order | null
  go: (path: string) => void
  toast: (message: string) => void
  /** Make the amount of a dish exact. Asks first if it would replace another restaurant's food. */
  setItem: (dishId: string, quantity: number) => Promise<void>
  orderAgain: (order: Order) => Promise<void>
  onPlaced: (order: Order) => void
  setLatest: (order: Order) => void
  saveMe: (me: Me) => Promise<void>
  /** Ask a guest to create an account or log in. */
  needAccount: () => void
  reloadCart: () => Promise<void>
  /** A guest is asked to confirm first, unless `sure`. */
  logOut: (sure?: boolean) => Promise<void>
  /** Load everything again, after Genie may have changed the cart or the rules. */
  refresh: () => Promise<void>
}
export const AppContext = createContext<AppState | null>(null)
export const useApp = () => use(AppContext)!
