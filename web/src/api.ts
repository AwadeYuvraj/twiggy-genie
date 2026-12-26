// Talks to the REST API. The login is an HttpOnly cookie, so no token is ever visible to this code.

export type Diet = 'veg' | 'jain' | 'eggetarian' | 'nonveg'
export type Status = 'PLACED' | 'ACCEPTED' | 'PREPARING' | 'OUT_FOR_DELIVERY' | 'DELIVERED' | 'CANCELLED'

export interface Rules { diet: Diet; allergens: string[]; city: string; budget: number }
export interface Me extends Rules { name: string; email: string | null; address: string; cities: string[]; known_allergens: string[] }
export interface Dish {
  dish_id: string; name: string; restaurant_id: string; restaurant: string; cuisine: string; price: number
  veg_type: 'veg' | 'egg' | 'nonveg'; spice_level: number; allergens: string[]; rating: number
  prep_minutes: number; eta_minutes: number; blocked: string | null
}
export interface Restaurant {
  restaurant_id: string; name: string; city: string; cuisine: string; rating: number; is_open: boolean
  distance_km: number; dishes_total: number; dishes_that_fit: number; fastest_eta_minutes: number | null
}
export interface Catalog { restaurants: Restaurant[]; dishes: Dish[] }
export interface CartLine {
  dish_id: string; name: string; veg_type: Dish['veg_type']; quantity: number; price: number; line_total: number; problem: string | null
  for_person: string // a friend in a group order, or empty
}
export interface Cart { restaurant_id: string | null; restaurant: string | null; items: CartLine[]; total: number; max_total: number | null; group_code: string | null }
export interface Weather { kind: 'rain' | 'hot' | 'cold' | 'mild'; degrees: number }
export interface Invite { host: string; restaurant: string; city: string; ordered: boolean }
export interface Group {
  code: string; host: string; restaurant: string; is_host: boolean; my_name: string; friends: string[]; cart: Cart
  status: Status | null; eta_minutes: number | null
}
export interface Preview {
  confirmation_id: string; expires_at: string; cart: Cart; address: string; eta_minutes: number
  over_usual_budget: boolean; needs_second_yes: boolean
}
export interface Order {
  order_id: string; status: Status; restaurant_id: string; restaurant: string; total: number; address: string
  items: { dish_id: string; name: string; quantity: number; price: number; for_person: string }[]
  eta_minutes: number; placed_at: string; age_seconds: number; can_cancel: boolean; stars: number | null
}

export interface GenieDish { dish_id: string; name: string; restaurant: string; price: number; veg_type: Dish['veg_type']; eta_minutes: number }
export interface Step {
  tool: string; args: Record<string, unknown>; ok: boolean
  result: { matches?: number; narrowing?: { rule: string; left: number; safety: boolean }[] } & Record<string, unknown>
}
export interface GenieReply {
  text: string; steps: Step[]; options: GenieDish[]; pending: string | null; placed: { order_id: string } | null
  mode: 'ai' | 'rules' | 'code'; model: string | null
}
export type GenieEvent = ({ type: 'step' } & Step) | { type: 'delta'; text: string } | ({ type: 'reply' } & GenieReply) | { type: 'error'; message: string }

export class ApiError extends Error {
  code: string
  details: Record<string, unknown>
  constructor(code: string, message: string, details: Record<string, unknown> = {}) {
    super(message)
    this.code = code
    this.details = details
  }
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  let reply: Response
  try {
    reply = await fetch('/api/v1' + path, {
      method,
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('OFFLINE', 'Could not reach Twiggy. Check your connection and try again.')
  }
  if (reply.status === 204) return undefined as T
  const data = await reply.json().catch(() => ({}))
  if (reply.ok) return data as T
  if (data.error) throw new ApiError(data.error, data.message, data)
  // FastAPI sends a string for our own errors and a list for invalid form values
  const detail = Array.isArray(data.detail) ? data.detail[0]?.msg?.replace(/^Value error, /, '') : data.detail
  throw new ApiError(String(reply.status), detail || 'Something went wrong. Please try again.')
}

/** Send Genie a message and hand over each event of the answer as it arrives. */
export async function chat(text: string, onEvent: (event: GenieEvent) => void): Promise<void> {
  const reply = await fetch('/api/v1/genie', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }),
  }).catch(() => { throw new ApiError('OFFLINE', 'Could not reach Twiggy. Check your connection and try again.') })
  if (!reply.ok || !reply.body) throw new ApiError(String(reply.status), 'Something went wrong. Please try again.')
  const reader = reply.body.pipeThrough(new TextDecoderStream()).getReader()
  let waiting = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    const events = (waiting + value).split('\n\n')
    waiting = events.pop()!
    for (const event of events) onEvent(JSON.parse(event.slice(6)) as GenieEvent)
  }
}
