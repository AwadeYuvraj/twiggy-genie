// Sounds are made in the browser, so there are no audio files. Each note is [frequency, start, length].
const NOTES: Record<string, [number, number, number][]> = {
  add: [[660, 0, 0.07]],
  placed: [[523, 0, 0.18], [659, 0.13, 0.18], [784, 0.26, 0.2], [1047, 0.4, 0.6]],
  step: [[784, 0, 0.14], [988, 0.13, 0.35]],
  home: [[988, 0, 0.5], [784, 0.32, 0.8]],
  off: [[392, 0, 0.2], [294, 0.18, 0.4]],
}
let audio: AudioContext | null = null
let muted = localStorage.getItem('muted') === '1'

export const isMuted = () => muted
export function setMuted(value: boolean) {
  muted = value
  localStorage.setItem('muted', value ? '1' : '0')
}

export function play(name: 'add' | 'placed' | 'step' | 'home' | 'off') {
  if (muted) return
  try {
    audio ??= new AudioContext()
    void audio.resume()
    for (const [frequency, start, length] of NOTES[name]) {
      for (const [multiple, volume] of [[1, 0.16], [2.76, 0.035]]) { // the second tone makes it sound like a bell
        const tone = audio.createOscillator(), gain = audio.createGain(), at = audio.currentTime + start
        tone.frequency.value = frequency * multiple
        gain.gain.setValueAtTime(0, at)
        gain.gain.linearRampToValueAtTime(volume, at + 0.012)
        gain.gain.exponentialRampToValueAtTime(0.0001, at + length)
        tone.connect(gain).connect(audio.destination)
        tone.start(at)
        tone.stop(at + length + 0.05)
      }
    }
  } catch { /* no sound on this device: ordering still works */ }
}
