import { Bot, Camera, MessageCircle, Phone, Play } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'

import { api, ApiError } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Button from '../ui/Button'
import Card from '../ui/Card'
import Field from '../ui/Field'

const PRIVACY_NOTICE =
  "We record your username, time zone, device type and what you do in the app, and the last 4 digits of the number you add, so the maker can see how it is used. Your parent's name, medicines and conversations are never shown on that page."

const STEPS = [
  { Icon: Camera, text: 'Photo of the prescription' },
  { Icon: Phone, text: 'We call them at each dose' },
  { Icon: MessageCircle, text: 'You get the answer' },
]

interface Errors {
  username?: string
  password?: string
  form?: string
}

/** The first screen: what this is, then sign up or log in. */
export default function SignIn({ parent }: { parent: boolean }) {
  const [joining, setJoining] = useState(true)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)
  const [visible, setVisible] = useState(false)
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

  return (
    <main className="mx-auto flex min-h-full max-w-md flex-col gap-3 px-4 pb-[calc(1.5rem+env(safe-area-inset-bottom))] pt-3 sm:pt-8">
      <Brand />
      <h1 className="text-2xl font-bold tracking-tight text-balance">A call to your parent at every dose, in their language.</h1>
      <ol className="grid grid-cols-3 gap-2 text-center">
        {STEPS.map(({ Icon, text }) => (
          <li key={text} className="flex flex-col items-center gap-1">
            <span className="grid size-10 place-items-center rounded-full bg-brand-soft text-brand-strong">
              <Icon size={20} aria-hidden />
            </span>
            <span className="text-sm leading-tight font-medium text-balance">{text}</span>
          </li>
        ))}
      </ol>
      <a href="/demo.mp4" className="mx-auto inline-flex min-h-11 items-center gap-2 px-3 font-semibold text-brand-strong underline-offset-4 hover:underline">
        <Play size={16} aria-hidden />
        Watch the demo video
      </a>
      {parent && <p className="text-muted">Sign in on this phone with the same account to answer the calls.</p>}
      <Card className="space-y-3 p-4!">
        <div role="group" aria-label="Sign up or log in" className="grid grid-cols-2 gap-2">
          <Button variant={joining ? 'soft' : 'secondary'} aria-pressed={joining} onClick={() => choose(true)}>
            Sign up
          </Button>
          <Button variant={joining ? 'secondary' : 'soft'} aria-pressed={!joining} onClick={() => choose(false)}>
            Log in
          </Button>
        </div>
        <form ref={form} onSubmit={submit} noValidate className="space-y-3">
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
                <button type="button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(!visible)} className="absolute inset-y-0 right-0 min-w-16 cursor-pointer rounded-xl px-3 text-sm font-semibold text-brand-strong">
                  {visible ? 'Hide' : 'Show'}
                </button>
              </div>
            )}
          </Field>
          {errors.form && <Banner>{errors.form}</Banner>}
          <Button type="submit" className="w-full" disabled={busy}>
            {busy ? 'Please wait…' : joining ? 'Create my account' : 'Log in'}
          </Button>
          <p className="text-xs text-muted text-pretty">{PRIVACY_NOTICE}</p>
        </form>
      </Card>
      <a href="/connect" className="mx-auto inline-flex min-h-11 items-center gap-2 px-3 font-semibold text-brand-strong underline-offset-4 hover:underline">
        <Bot size={18} aria-hidden />
        Connect your AI agent
      </a>
    </main>
  )
}
