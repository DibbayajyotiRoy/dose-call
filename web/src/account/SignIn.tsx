import { Play } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'

import { api, ApiError } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Bubble from '../ui/Bubble'
import Button from '../ui/Button'
import Capsule from '../ui/Capsule'
import { BUTTON_CLASS, VARIANTS } from '../ui/buttonStyle'
import Field from '../ui/Field'
import Panel from '../ui/Panel'
import { smooth } from '../ui/smooth'

const PRIVACY_NOTICE =
  'We record your username, time zone, device type, what you do here and the last 4 digits of any number you add. Never names, medicines or conversations.'

interface Errors {
  username?: string
  password?: string
  form?: string
}

const QUIET = `${BUTTON_CLASS} ${VARIANTS.quiet} min-h-11! px-3!`

// one real exchange, and what it becomes on the child's screen
const EXCHANGE = [
  { who: 'Dose Call', said: 'মা, প্রেশারের ওষুধ খেয়েছেন?', english: 'Ma, have you taken your blood pressure tablet?' },
  { who: 'Ma', said: 'ভুলে গেছি', english: 'I forgot.' },
]
// where it fits without scrolling
const CAPSULE_ROOM = '(min-width: 64rem) and (min-height: 45rem), (max-width: 63.99rem) and (min-height: 46rem)'
const ROW = 'grid grid-cols-[6rem_1fr] items-baseline gap-x-3 py-3'

/** The first screen: what this is, then sign up or log in. */
export default function SignIn({ parent }: { parent: boolean }) {
  const [joining, setJoining] = useState(true)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)
  const [visible, setVisible] = useState(false)
  const [trying, setTrying] = useState(false)
  const [tryError, setTryError] = useState('')
  const form = useRef<HTMLFormElement>(null)

  function focus(field: string) {
    requestAnimationFrame(() => (form.current?.elements.namedItem(field) as HTMLInputElement | null)?.focus())
  }

  function choose(next: boolean) {
    smooth(() => {
      setJoining(next)
      setPassword('')
      setVisible(false)
      setErrors({})
    })
    focus('username')
  }

  function show(found: Errors) {
    setErrors(found)
    const first = found.username ? 'username' : found.password ? 'password' : ''
    if (first) focus(first)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const name = username.trim().toLowerCase()
    const found: Errors = {}
    if (!name) found.username = 'Type your username.'
    else if (joining && !/^[a-z0-9_]{3,24}$/.test(name)) found.username = 'Use 3 to 24 letters, numbers or _.'
    if (!password) found.password = 'Type your password.'
    else if (joining && (password.length < 8 || password.length > 128)) found.password = 'Use 8 to 128 characters.'
    if (found.username || found.password) return show(found)
    setErrors({})
    setBusy(true)
    try {
      await (joining ? api.signUp(name, password) : api.logIn(name, password)) // reloads, signed in
    } catch (failure) {
      const { status, message } = failure as ApiError
      show(status === 409 ? { username: message } : status === 401 ? { password: message } : { form: message })
      setBusy(false)
    }
  }

  async function trySample() {
    setTrying(true)
    setTryError('')
    try {
      await api.trySample() // reloads, on the sample's Home
    } catch (failure) {
      setTryError((failure as Error).message)
      setTrying(false)
    }
  }

  return (
    <main className="mx-auto flex min-h-full max-w-md flex-col gap-2 px-4 pb-[calc(0.5rem+env(safe-area-inset-bottom))] pt-1 sm:pt-4 lg:max-w-5xl lg:px-8">
      <header className="flex items-center justify-between gap-x-3">
        <Brand />
        <a href="/demo.mp4" className={`${QUIET} -mr-3`}>
          <Play size={16} aria-hidden />
          Demo video
        </a>
      </header>
      <div className="grid grid-cols-1 gap-x-16 gap-y-3 lg:my-auto lg:grid-cols-[minmax(0,1fr)_25rem]">
        <div className="flex min-w-0 flex-col justify-center gap-10">
          <div>
            {!parent && <Capsule mood="greeting" room={CAPSULE_ROOM} className="h-18 w-full [@media(min-height:52rem)]:h-32 lg:-ml-14 lg:h-48! lg:w-80" />}
            <h1 className="text-[1.5rem] font-semibold leading-tight text-balance lg:text-[2.5rem]">Did Ma take her medicine?</h1>
            <p className="mt-1 leading-snug text-muted text-pretty lg:mt-3 lg:text-lg">We phone your family at each medicine time, in their language, and tell you what they said.</p>
          </div>
          <ul aria-label="An example call" className="divide-y divide-line border-t border-line max-lg:hidden">
            {EXCHANGE.map(({ who, said, english }) => (
              <li key={who} className={ROW}>
                <span className="text-[0.875rem] text-muted">{who}</span>
                <span>
                  <span lang="bn" className="block text-xl leading-normal">
                    {said}
                  </span>
                  <span className="block text-[0.875rem] text-muted">{english}</span>
                </span>
              </li>
            ))}
            <li className={ROW}>
              <span className="text-[0.875rem] text-muted">You see</span>
              <span className="flex items-center gap-2 font-medium">
                <Bubble state="not_yet" className="size-5" />
                Ma has not taken it yet
              </span>
            </li>
          </ul>
        </div>
        <Panel className="p-4 lg:self-center lg:p-6">
          {parent ? (
            <p className="mb-3 font-medium leading-snug text-pretty">Sign in on this phone with the same account to answer the calls.</p>
          ) : (
            <div className="mb-3 space-y-2 border-b border-line pb-3 text-center">
              <Button className="w-full" disabled={trying || busy} onClick={trySample}>
                {trying ? 'Please wait…' : 'Try a sample family'}
              </Button>
              <p className="text-[0.875rem] leading-tight text-muted">No sign-up. Nobody gets called.</p>
              {tryError && <Banner>{tryError}</Banner>}
            </div>
          )}
          <form ref={form} onSubmit={submit} noValidate aria-label={joining ? 'Sign up' : 'Log in'} className="space-y-3">
            <Field label="Username" error={errors.username}>
              {(control) => <input {...control} name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={24} value={username} onChange={(e) => setUsername(e.target.value)} />}
            </Field>
            <Field label="Password" hint={joining ? 'At least 8 characters' : undefined} error={errors.password}>
              {(control) => (
                <div className="relative">
                  <input
                    {...control}
                    className={`${control.className} pr-20!`}
                    name="password"
                    type={visible ? 'text' : 'password'}
                    autoComplete={joining ? 'new-password' : 'current-password'}
                    autoCapitalize="none"
                    spellCheck={false}
                    maxLength={128}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <button type="button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(!visible)} className="absolute inset-y-0 right-0 min-w-16 cursor-pointer rounded-[10px] px-3 text-[0.875rem] font-medium text-muted hover:text-ink">
                    {visible ? 'Hide' : 'Show'}
                  </button>
                </div>
              )}
            </Field>
            {errors.form && <Banner>{errors.form}</Banner>}
            <Button type="submit" variant={parent ? 'primary' : 'secondary'} className="w-full" disabled={busy || trying}>
              {busy ? 'Please wait…' : joining ? 'Create my account' : 'Log in'}
            </Button>
            <p className="text-[0.875rem] leading-snug text-muted text-pretty">{PRIVACY_NOTICE}</p>
          </form>
          <div className="-mx-3 -mb-2 mt-1 flex flex-wrap justify-between">
            <button type="button" onClick={() => choose(!joining)} className={QUIET}>
              {joining ? 'Log in' : 'Sign up'}
            </button>
            <a href="/connect" className={QUIET}>
              Connect your AI agent
            </a>
          </div>
        </Panel>
      </div>
    </main>
  )
}
