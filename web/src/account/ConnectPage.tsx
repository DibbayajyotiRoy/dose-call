import { ArrowLeft, Copy } from 'lucide-react'
import { useCallback, useEffect, useState, type ReactNode } from 'react'

import { api, MCP_URL, token } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Button from '../ui/Button'
import Card from '../ui/Card'
import { parseStamp } from '../ui/format'

const AGENTS = ['Claude Code', 'Codex', 'Other'] as const
type Agent = (typeof AGENTS)[number]

/** What to paste, per agent: [name, text]. */
const steps = (agent: Agent, key: string): [string, string][] =>
  ({
    'Claude Code': [['Claude Code command', `claude mcp add --transport http dose-call ${MCP_URL} --header "Authorization: Bearer ${key}"`]],
    Codex: [['Codex commands', `export DOSE_CALL_KEY="${key}"\ncodex mcp add dose-call --url ${MCP_URL} --bearer-token-env-var DOSE_CALL_KEY`]],
    Other: [
      ['Address', MCP_URL],
      ['Header', `Authorization: Bearer ${key}`],
    ],
  } satisfies Record<Agent, [string, string][]>)[agent]

const ASK = ['Did Ma take her medicine today?', "How did this week's calls go?", 'Move the blood pressure tablet to 9 PM.', 'Call Ma now.']

function Step({ number, title, children }: { number: number; title: string; children: ReactNode }) {
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-3 text-lg font-bold">
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-brand-soft text-base text-brand-strong">{number}</span>
        {title}
      </h2>
      {children}
    </Card>
  )
}

/** /connect: the guide, readable by anyone, and the key. The key lives only in this component: leaving the page forgets it. */
export default function ConnectPage() {
  const signedIn = Boolean(token())
  const [createdAt, setCreatedAt] = useState<string | null>() // undefined: not known yet
  const [key, setKey] = useState('')
  const [agent, setAgent] = useState<Agent>('Claude Code')
  const [confirming, setConfirming] = useState<boolean>() // false: just cancelled, so take the focus back
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState({ name: '', note: '' })

  const load = useCallback(() => {
    api.agentKey().then(
      (result) => {
        setCreatedAt(result.created_at)
        setError('')
      },
      (failure: Error) => setError(failure.message),
    )
  }, [])

  useEffect(() => {
    document.title = 'Connect your AI agent · Dose Call'
    if (signedIn) load()
  }, [load, signedIn])

  async function change(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setCopied({ name: '', note: '' })
    try {
      await action()
      setConfirming(undefined)
    } catch (failure) {
      setError((failure as Error).message)
    }
    setBusy(false)
  }

  const create = () =>
    change(async () => {
      const made = await api.createAgentKey()
      setKey(made.key)
      setCreatedAt(made.created_at)
    })

  const remove = () =>
    change(async () => {
      await api.removeAgentKey()
      setKey('')
      setCreatedAt(null)
    })

  async function copy(name: string, text: string) {
    setCopied({ name: '', note: '' })
    try {
      await navigator.clipboard.writeText(text)
      setCopied({ name, note: 'Copied' })
    } catch {
      setCopied({ name, note: 'Could not copy. Select the text and copy it yourself.' })
    }
  }

  const block = ([name, text]: [string, string], focus = false) => (
    <div key={name}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold">{name}</span>
        {key && (
          <Button variant="quiet" autoFocus={focus} aria-label={`Copy ${name}`} onClick={() => void copy(name, text)}>
            <Copy size={18} aria-hidden />
            Copy
          </Button>
        )}
      </div>
      <pre className="select-all whitespace-pre-wrap break-all rounded-xl bg-canvas p-3 text-sm ring-1 ring-inset ring-line">{text}</pre>
      <p role="status" className="mt-1.5 text-sm font-semibold text-brand-strong empty:hidden">
        {copied.name === name && copied.note}
      </p>
    </div>
  )

  return (
    <main className="mx-auto max-w-[45rem] space-y-4 px-4 pb-8 pt-4 sm:px-6 sm:pt-8">
      <div className="flex items-center justify-between gap-3">
        <Brand />
        <a href="/" className="inline-flex min-h-12 items-center gap-2 px-3 font-semibold text-brand-strong underline-offset-4 hover:underline">
          <ArrowLeft size={18} aria-hidden />
          {signedIn ? 'Home' : 'Sign up'}
        </a>
      </div>
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-balance">Connect your AI agent</h1>
        <p className="mt-1 text-pretty text-muted">Use Dose Call from Claude Code or Codex. Do this on the computer where you use them; it takes three steps.</p>
      </div>

      <Step number={1} title="Make your key">
        {error && <Banner>{error}</Banner>}
        {!signedIn ? (
          <a href="/" className="flex min-h-12 items-center justify-center rounded-2xl bg-brand px-5 py-3 text-center font-semibold text-white">
            Sign up or log in first
          </a>
        ) : createdAt === undefined ? (
          error ? (
            <Button variant="secondary" className="w-full" onClick={load}>
              Try again
            </Button>
          ) : (
            <p role="status">Loading…</p>
          )
        ) : createdAt === null ? (
          <Button className="w-full" autoFocus={confirming === false} disabled={busy} onClick={() => void create()}>
            {busy ? 'Creating…' : 'Create a key'}
          </Button>
        ) : (
          <>
            {key ? (
              <>
                <Banner tone="warning">Copy it now. We can't show it again.</Banner>
                {block(['Key', key], true)}
              </>
            ) : (
              <p className="text-pretty">
                You made a key on {parseStamp(createdAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })}. Lost it? Make a new one.
              </p>
            )}
            {confirming ? (
              <div role="group" aria-label="Make a new key" className="space-y-3">
                <p className="text-pretty">The old key will stop working. Make a new one?</p>
                <div className="flex flex-wrap gap-2">
                  <Button className="flex-1" disabled={busy} onClick={() => void create()}>
                    {busy ? 'Creating…' : 'Yes, make it'}
                  </Button>
                  <Button variant="secondary" className="flex-1" autoFocus disabled={busy} onClick={() => setConfirming(false)}>
                    Cancel
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" className="flex-1" autoFocus={confirming === false} disabled={busy} onClick={() => setConfirming(true)}>
                  Make a new key
                </Button>
                <Button variant="danger" className="flex-1" disabled={busy} onClick={() => void remove().then(() => setConfirming(false))}>
                  Remove key
                </Button>
              </div>
            )}
          </>
        )}
        <p className="text-pretty text-sm text-muted">Anyone with this key can see your parent's medicines and answers and start calls, so keep it private.</p>
      </Step>

      <Step number={2} title="Paste this in your terminal">
        <fieldset>
          <legend className="sr-only">Which agent do you use?</legend>
          <div className="flex gap-1 rounded-2xl bg-line/60 p-1">
            {AGENTS.map((name) => (
              <label key={name} className="grid min-h-11 flex-1 cursor-pointer place-items-center rounded-xl px-1 text-center text-sm font-semibold has-checked:bg-surface has-focus-visible:outline-3 has-focus-visible:outline-amber-500">
                <input type="radio" name="agent" className="sr-only" checked={agent === name} onChange={() => setAgent(name)} />
                {name}
              </label>
            ))}
          </div>
        </fieldset>
        {agent === 'Other' && <p className="text-pretty">Add these in your agent's MCP settings. It needs to support remote MCP servers (Streamable HTTP) with a custom header.</p>}
        {steps(agent, key || 'YOUR_KEY').map((step) => block(step))}
        {!key && <p className="text-pretty text-sm text-muted">Make a key in step 1 and it is filled in here for you.</p>}
        {agent === 'Codex' && <p className="text-pretty text-sm text-muted">Codex reads the key from DOSE_CALL_KEY each time it starts. To keep it after you close the terminal, add the first line to your shell profile (such as ~/.bashrc or ~/.zshrc).</p>}
      </Step>

      <Step number={3} title="Start your agent and ask">
        <ul className="space-y-2">
          {ASK.map((question) => (
            <li key={question} className="w-fit rounded-2xl bg-brand-soft px-4 py-2 font-medium text-brand-strong">
              {question}
            </li>
          ))}
        </ul>
        <p className="text-pretty text-sm text-muted">"Call Ma now" rings your parent for real, within your usual daily limit. Your agent can't see or change the phone number. Claude's website and phone app aren't supported yet.</p>
      </Step>
    </main>
  )
}
