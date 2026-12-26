// Real photos, one per kind of dish. Who took each one is listed in /assets/food/credits.html.
import { Utensils } from 'lucide-react'
import { useState } from 'react'

const slug = (dish: string) => dish.toLowerCase().replaceAll(' ', '-')

/** `large` is for covers. Everything else gets a small file, so menus load fast on a phone. */
export function Photo({ dish, large }: { dish: string; large?: boolean }) {
  const [missing, setMissing] = useState('')
  if (missing === dish) return <span className="photo none"><Utensils aria-hidden="true" /></span>
  return <img className="photo" src={`/assets/food/${slug(dish)}${large ? '' : '-small'}.webp`} alt="" loading="lazy" decoding="async" onError={() => setMissing(dish)} />
}
