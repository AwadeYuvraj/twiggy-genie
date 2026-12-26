import { BadgeCheck, LogIn, ShieldCheck, UserPlus, Wallet } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { ApiError, api, type Me, type Rules } from './api'
import { RuleFields } from './parts'
import { Photo } from './photo'

const START: Rules = { diet: 'veg', allergens: [], city: 'Bengaluru', budget: 500 }
type Step = 'login' | 'signup' | 'guest'

/** Log in, sign up, or look around as a guest. A guest who wants to order passes `guest`, and keeps cart and rules. */
function AuthForm({ step, onStep, onDone, guest }: { step: Step; onStep: (step: Step) => void; onDone: () => Promise<void>; guest?: Me }) {
  const [rules, setRules] = useState<Rules>(guest ?? START)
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
      await onDone()
    } catch (e) {
      setError((e as ApiError).message)
      setBusy(false)
    }
  }
  const title = guest ? (step === 'login' ? 'Log in to order' : 'Create an account to order')
    : step === 'login' ? 'Welcome back' : 'What should we never get wrong?'

  return (
    <form className="form" onSubmit={send} key={step}>
      <h2>{title}</h2>
      {guest && <p className="note">Your cart comes with you. An account keeps your orders, so you can track and repeat them.</p>}
      {step === 'signup' && <label>Your name<input name="name" required maxLength={60} autoComplete="name" defaultValue={guest?.name === 'Guest' ? '' : guest?.name} /></label>}
      {step !== 'guest' && <>
        <label>Email<input type="email" name="email" required autoComplete="email" /></label>
        <label>Password<input type="password" name="password" required minLength={step === 'signup' ? 8 : 1} autoComplete={step === 'signup' ? 'new-password' : 'current-password'} /></label>
      </>}
      {step !== 'login' && !guest && <RuleFields rules={rules} onChange={setRules} />}
      {error && <p className="err" role="alert">{error}</p>}
      <button className="btn go wide" disabled={busy}>{busy ? 'One moment' : step === 'login' ? 'Log in' : step === 'signup' ? 'Create account' : 'Start looking'}</button>
      {step === 'login' ? <>
        {!guest && <button type="button" className="btn wide" onClick={() => onStep('guest')}>Look around without an account</button>}
        <p className="note">New here? <button type="button" className="btn quiet" onClick={() => onStep('signup')}>Create an account</button></p>
      </> : <button type="button" className="btn quiet" onClick={() => onStep('login')}>I have an account, log in</button>}
      {step === 'guest' && <p className="note">You can browse, ask Genie and fill a cart. To place an order you will need an account.</p>}
    </form>
  )
}

/** Shown over the page when a guest tries to order. */
export function AccountGate({ me, onDone }: { me: Me; onDone: () => Promise<void> }) {
  const [step, setStep] = useState<Step>('signup')
  return <AuthForm step={step} onStep={setStep} onDone={onDone} guest={me} />
}

export function Auth({ onDone }: { onDone: () => Promise<void> }) {
  const [step, setStep] = useState<Step>('login')
  return (
    <div className="auth">
      <section className="authL">
        <div className="plates"><Photo dish="Veg Thali" large /><Photo dish="Masala Dosa" /><Photo dish="Gulab Jamun" /></div>
        <span className="mark">twiggy <b>genie</b></span>
        <div>
          <h1>Say it once.<br />Get it right.</h1>
          <p>Every dish is checked against your diet, allergies and budget, and nothing is ordered until you approve the ticket.</p>
          <ul className="proof">
            <li><ShieldCheck aria-hidden="true" />Allergies are never overruled</li>
            <li><Wallet aria-hidden="true" />Spending limits are kept</li>
            <li><BadgeCheck aria-hidden="true" />You approve every order</li>
          </ul>
        </div>
      </section>
      <section className="authR">
        <button type="button" className="btn swapb" onClick={() => setStep(step === 'login' ? 'signup' : 'login')}>
          {step === 'login' ? <><UserPlus aria-hidden="true" />Sign up</> : <><LogIn aria-hidden="true" />Log in</>}
        </button>
        <div><AuthForm step={step} onStep={setStep} onDone={onDone} /><a className="credit" href="/assets/food/credits.html">Photo credits</a></div>
      </section>
    </div>
  )
}
