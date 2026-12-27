import { Play } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'

import { api, ApiError } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Button from '../ui/Button'
import Field from '../ui/Field'

const PRIVACY_NOTICE =
  'We record your username, time zone, device type, what you do here and the last 4 digits of any number you add. Never names, medicines or conversations.'

interface Errors {
  username?: string
  password?: string
  form?: string
}

const LINK = 'inline-flex min-h-11 items-center gap-1.5 font-semibold underline underline-offset-4 decoration-edge'
const ASKED = 'text-xl font-semibold leading-normal lg:text-3xl lg:leading-normal'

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
    setJoining(next)
    setPassword('')
    setVisible(false)
    setErrors({})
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
    <main className="mx-auto flex min-h-full max-w-md flex-col px-4 pb-[calc(0.5rem+env(safe-area-inset-bottom))] pt-1 sm:pt-4 lg:max-w-5xl">
      <header className="flex flex-wrap items-center justify-between gap-x-3">
        <Brand />
        <a href="/demo.mp4" className={LINK}>
          <Play size={16} aria-hidden />
          Demo video
        </a>
      </header>
      <div className="grid grid-cols-1 gap-x-16 lg:my-auto lg:grid-cols-[1.25fr_1fr] lg:items-center">
        <div>
          <h1 className="mt-1 text-[1.875rem] font-bold leading-[1.08] text-balance sm:text-4xl lg:mt-0 lg:text-6xl">Did Ma take her medicine?</h1>
          <p className="mt-1 leading-snug text-pretty lg:mt-4 lg:text-xl">We phone your family at each medicine time, in their language, and tell you what they said.</p>
          {/* what a call actually asks */}
          <ul aria-label="What the call asks" className="mt-2 border-l-4 border-ink pl-3 lg:mt-6 lg:space-y-2">
            <li lang="bn" className={ASKED}>
              মা, প্রেশারের ওষুধ খেয়েছেন?
            </li>
            <li lang="hi" className={ASKED}>
              माँ, बीपी की दवा ले ली?
            </li>
            <li className="text-[0.875rem] leading-snug text-muted lg:text-lg">English: Ma, have you taken your medicine?</li>
          </ul>
        </div>
        <div className="mt-4 lg:mt-0 max-lg:[@media(max-height:760px)]:mt-2">
          {!parent && (
            <div className="mb-2 space-y-1 border-b border-line pb-2 text-center">
              <Button variant="strong" className="w-full" disabled={trying || busy} onClick={trySample}>
                {trying ? 'Please wait…' : 'Try a sample family'}
              </Button>
              <p className="text-[0.875rem] leading-tight text-muted">No sign-up. Nobody gets called.</p>
              {tryError && <Banner>{tryError}</Banner>}
            </div>
          )}
          {parent && <p className="mb-2 font-semibold leading-snug text-pretty">Sign in on this phone with the same account to answer the calls.</p>}
          <form ref={form} onSubmit={submit} noValidate aria-label={joining ? 'Sign up' : 'Log in'} className="space-y-3 max-lg:[@media(max-height:760px)]:space-y-2">
            <Field label="Username" hint={joining ? '3 to 24 letters, numbers or _.' : undefined} error={errors.username}>
              {(control) => <input {...control} name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={24} value={username} onChange={(e) => setUsername(e.target.value)} />}
            </Field>
            <Field label="Password" hint={joining ? 'At least 8 characters.' : undefined} error={errors.password}>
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
                  <button type="button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(!visible)} className="absolute inset-y-0 right-0 min-w-16 cursor-pointer rounded-[10px] px-3 font-semibold underline underline-offset-4">
                    {visible ? 'Hide' : 'Show'}
                  </button>
                </div>
              )}
            </Field>
            {errors.form && <Banner>{errors.form}</Banner>}
            <Button type="submit" className="w-full" disabled={busy || trying}>
              {busy ? 'Please wait…' : joining ? 'Create my account' : 'Log in'}
            </Button>
            <p className="text-[0.875rem] leading-tight text-muted text-pretty">{PRIVACY_NOTICE}</p>
          </form>
          <div className="flex flex-wrap justify-between gap-x-4">
            <button type="button" onClick={() => choose(!joining)} className={`${LINK} min-w-11`}>
              {joining ? 'Log in' : 'Sign up'}
            </button>
            <a href="/connect" className={LINK}>
              Connect your AI agent
            </a>
          </div>
        </div>
      </div>
    </main>
  )
}
