import { useCallback, useEffect, useState } from 'react'

import { api, MCP_URL, token } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Button from '../ui/Button'
import { BUTTON_CLASS, VARIANTS } from '../ui/buttonStyle'
import { parseStamp } from '../ui/format'
import { agentPrompt, claudeCommand, codexCommands } from './agentPrompt'

const AGENTS = ['Claude Code', 'Codex', 'Other'] as const
type Agent = (typeof AGENTS)[number]

/** What to paste by hand, per agent: [name, text]. */
const steps = (agent: Agent, key: string): [string, string][] =>
  ({
    'Claude Code': [['Claude Code command', claudeCommand(key)]],
    Codex: [['Codex commands', codexCommands(key)]],
    Other: [
      ['Address', MCP_URL],
      ['Header', `Authorization: Bearer ${key}`],
    ],
  } satisfies Record<Agent, [string, string][]>)[agent]

const ASK = ['Did Ma take her medicine today?', "How did this week's calls go?", 'Move the blood pressure tablet to 9 PM.', 'Call Ma now.']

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

  const status = (name: string) => (
    <p role="status" className="font-semibold leading-snug empty:hidden">
      {copied.name === name && copied.note}
    </p>
  )

  const block = ([name, text]: [string, string]) => (
    <div key={name}>
      <div className="flex min-h-11 items-center justify-between gap-2">
        <span className="font-semibold">{name}</span>
        {key && (
          <Button variant="quiet" className="min-h-11" aria-label={`Copy ${name}`} onClick={() => void copy(name, text)}>
            Copy
          </Button>
        )}
      </div>
      <pre className="select-all whitespace-pre overflow-x-auto sm:whitespace-pre-wrap sm:break-all rounded-[10px] border border-line p-2 text-[0.875rem] leading-snug">{text}</pre>
      {status(name)}
    </div>
  )

  // the one main action: get a key, or copy the prompt once it has one
  let action
  if (!signedIn) {
    action = (
      <a href="/" className={`${BUTTON_CLASS} w-full ${VARIANTS.primary}`}>
        Sign up to get your key
      </a>
    )
  } else if (createdAt === undefined) {
    action = error ? (
      <Button variant="secondary" className="w-full" onClick={load}>
        Try again
      </Button>
    ) : (
      <p role="status">Loading…</p>
    )
  } else if (createdAt === null) {
    action = (
      <Button className="w-full" autoFocus={confirming === false} disabled={busy} onClick={() => void create()}>
        {busy ? 'Making…' : 'Make my key'}
      </Button>
    )
  } else if (key) {
    action = (
      <div className="space-y-2">
        <Banner tone="warning">Your key is filled in below. Copy it now, we can't show it again.</Banner>
        <Button autoFocus className="w-full" onClick={() => void copy('prompt', agentPrompt(key))}>
          Copy
        </Button>
        {status('prompt')}
      </div>
    )
  } else {
    action = (
      <p className="leading-snug text-pretty">
        You made a key on {parseStamp(createdAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })}. We can't show it again. To fill it in here, make a new one.
      </p>
    )
  }

  const summary = 'min-h-11 cursor-pointer py-2 text-lg font-bold'

  return (
    <main className="mx-auto max-w-[36rem] px-4 pb-3 pt-1 sm:px-6 sm:pt-3 lg:max-w-6xl">
      <div className="flex flex-wrap items-center justify-between gap-x-3 border-b border-line">
        <Brand />
        <a href="/" className="inline-flex min-h-11 min-w-11 items-center justify-end font-semibold underline underline-offset-4">
          {signedIn ? 'Home' : 'Sign up'}
        </a>
      </div>

      <h1 className="mt-3 text-[1.75rem] font-bold leading-[1.1] text-balance">Connect your AI agent</h1>
      <p className="leading-snug text-pretty">Ask Claude Code or Codex how the calls went, or change the schedule.</p>

      <div className="mt-4 grid grid-cols-1 items-start gap-x-10 gap-y-4 lg:grid-cols-2">
        <section aria-labelledby="paste" className="min-w-0 space-y-3">
          <h2 id="paste" className="text-xl font-bold leading-tight">
            Paste this into your agent
          </h2>
          {error && <Banner>{error}</Banner>}
          {action}
          {createdAt &&
            (confirming ? (
              <div role="group" aria-label="Make a new key" className="space-y-2">
                <p className="leading-snug">The old key will stop working. Make a new one?</p>
                <div className="flex flex-wrap gap-2">
                  <Button variant="strong" className="flex-1" disabled={busy} onClick={() => void create()}>
                    {busy ? 'Making…' : 'Yes, make it'}
                  </Button>
                  <Button variant="secondary" className="flex-1" autoFocus disabled={busy} onClick={() => setConfirming(false)}>
                    Cancel
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap justify-between gap-2">
                <Button variant="quiet" className="min-h-11 px-0!" autoFocus={confirming === false} disabled={busy} onClick={() => setConfirming(true)}>
                  Make a new key
                </Button>
                <Button variant="danger" className="min-h-11 px-0!" disabled={busy} onClick={() => void remove().then(() => setConfirming(false))}>
                  Remove key
                </Button>
              </div>
            ))}
          <pre tabIndex={0} aria-label="Set-up prompt" className="h-24 select-all overflow-auto whitespace-pre-wrap wrap-anywhere rounded-[10px] bg-foil p-3 text-[0.875rem] leading-snug max-sm:[mask-image:linear-gradient(black_55%,transparent)] sm:h-auto sm:max-h-[28dvh] lg:max-h-[42dvh]">
            {agentPrompt(key || 'YOUR_KEY')}
          </pre>
          <p className="text-[0.875rem] leading-snug text-muted text-pretty">Anyone with your key can see your parent's medicines and answers and start calls. Keep it private.</p>
        </section>

        <div className="min-w-0 divide-y divide-line border-y border-line">
          <details>
            <summary className={summary}>Or do it by hand</summary>
            <div className="space-y-2 pb-1">
              {key && block(['Key', key])}
              <p className="leading-snug">Run this in a terminal on the computer where you use your agent.</p>
              <fieldset>
                <legend className="sr-only">Which agent do you use?</legend>
                <div className="flex border-b border-line">
                  {AGENTS.map((name) => (
                    <label key={name} className="-mb-px grid min-h-11 flex-1 cursor-pointer place-items-center border-b-[3px] border-transparent px-1 text-center font-semibold text-muted has-checked:border-ink has-checked:text-ink has-focus-visible:outline-3 has-focus-visible:outline-ink">
                      <input type="radio" name="agent" className="sr-only" checked={agent === name} onChange={() => setAgent(name)} />
                      {name}
                    </label>
                  ))}
                </div>
              </fieldset>
              {agent === 'Other' && <p className="leading-snug">Add these in your agent's MCP settings. It needs to support remote MCP servers (Streamable HTTP) with a custom header.</p>}
              {steps(agent, key || 'YOUR_KEY').map(block)}
              {agent === 'Codex' && <p className="text-[0.875rem] leading-snug text-muted">Codex reads the key from DOSE_CALL_KEY each time it starts. To keep it after you close the terminal, add the first line to your shell profile (such as ~/.bashrc or ~/.zshrc).</p>}
            </div>
          </details>
          <details>
            <summary className={summary}>Then ask it</summary>
            <ul className="border-l-4 border-ink pl-3 font-medium">
              {ASK.map((question) => (
                <li key={question}>{question}</li>
              ))}
            </ul>
            <p className="py-2 text-[0.875rem] leading-snug text-muted text-pretty">"Call Ma now" rings your parent for real, within your usual daily limit. Your agent can't see or change the phone number. Claude's website and phone app aren't supported yet.</p>
          </details>
        </div>
      </div>
    </main>
  )
}
