// Speech in and out, with what the browser already has. Nothing is recorded or sent by us.
import { useState } from 'react'
import { play } from './sound'

// Not in TypeScript's library yet, and missing in some browsers
interface Listener { lang: string; onresult: (e: { results: { 0: { transcript: string } }[] }) => void; onend: () => void; onerror: () => void; start: () => void; stop: () => void }
const speech = window as unknown as Record<string, (new () => Listener) | undefined>
const Recognition = speech.SpeechRecognition ?? speech.webkitSpeechRecognition

/** Listen for one sentence. `toggle` starts, or stops early. */
export function useEar(onHeard: (text: string) => void, onProblem: (message: string) => void) {
  const [ear, setEar] = useState<Listener | null>(null)
  const toggle = () => {
    if (ear) return ear.stop()
    if (!Recognition) return onProblem('This browser cannot listen. Chrome and Edge can.')
    const next = new Recognition()
    next.lang = 'en-IN' // also hears Hinglish
    next.onresult = e => onHeard(e.results[0][0].transcript)
    next.onend = () => setEar(null)
    next.onerror = () => onProblem('I could not hear that. Check that the microphone is allowed.')
    next.start()
    play('add')
    setEar(next)
  }
  return { listening: !!ear, toggle }
}

export function speak(text: string) {
  if (!('speechSynthesis' in window)) return
  speechSynthesis.cancel()
  const words = new SpeechSynthesisUtterance(text)
  words.lang = 'en-IN'
  speechSynthesis.speak(words)
}
