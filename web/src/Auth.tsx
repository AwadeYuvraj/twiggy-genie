import { useState, type FormEvent } from 'react'
import { ApiError, api, type Rules } from './api'
import { Art } from './art'
import { RuleFields } from './parts'

const START: Rules = { diet: 'veg', allergens: [], city: 'Bengaluru', budget: 500 }

export function Auth({ onDone }: { onDone: () => void }) {
  const [step, setStep] = useState<'login' | 'signup' | 'guest'>('login')
  const [rules, setRules] = useState(START)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const send = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = (name: string) => String(form.get(name) ?? '')
    setBusy(true)
    setError('')
    try {
      if (step === 'login') await api('POST', '/auth/login', { email: text('email'), password: text('password') })
      if (step === 'signup') await api('POST', '/auth/signup', { email: text('email'), password: text('password'), name: text('name'), profile: rules })
      if (step === 'guest') await api('POST', '/auth/guest', rules)
      onDone()
    } catch (e) {
      setError((e as ApiError).message)
      setBusy(false)
    }
  }
  const show = (next: typeof step) => { setStep(next); setError('') }

  return (
    <div className="auth">
      <section className="authL">
        <div className="plates"><Art dish="Veg Thali" /><Art dish="Masala Dosa" /><Art dish="Gulab Jamun" /></div>
        <span className="mark">twiggy <b>genie</b></span>
        <div>
          <h1>Say it once.<br />Get it right.</h1>
          <p>Every dish is checked against your diet, allergies and budget, and nothing is ordered until you approve the ticket.</p>
        </div>
      </section>
      <section className="authR">
        <form className="form" onSubmit={send} key={step}>
          <h2>{step === 'login' ? 'Welcome back' : 'What should we never get wrong?'}</h2>
          {step === 'signup' && <label>Your name<input name="name" required maxLength={60} autoComplete="name" /></label>}
          {step !== 'guest' && <>
            <label>Email<input type="email" name="email" required autoComplete="email" /></label>
            <label>Password<input type="password" name="password" required minLength={step === 'signup' ? 8 : 1} autoComplete={step === 'signup' ? 'new-password' : 'current-password'} /></label>
          </>}
          {step !== 'login' && <RuleFields rules={rules} onChange={setRules} />}
          {error && <p className="err" role="alert">{error}</p>}
          <button className="btn go wide" disabled={busy}>{busy ? 'One moment' : step === 'login' ? 'Sign in' : 'Save and start'}</button>
          {step === 'login' ? <>
            <button type="button" className="btn wide" onClick={() => show('guest')}>Try without an account</button>
            <p className="note">New here? <button type="button" className="btn quiet" onClick={() => show('signup')}>Create an account</button></p>
          </> : <button type="button" className="btn quiet" onClick={() => show('login')}>Back to sign in</button>}
        </form>
      </section>
    </div>
  )
}
