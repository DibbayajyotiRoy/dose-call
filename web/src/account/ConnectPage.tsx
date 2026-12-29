import { Copy } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'

import { api, MCP_URL, token } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Button from '../ui/Button'
import { BUTTON_CLASS, VARIANTS } from '../ui/buttonStyle'
import { parseStamp } from '../ui/format'
import Panel from '../ui/Panel'
import { smooth } from '../ui/smooth'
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

const QUIET = `${BUTTON_CLASS} ${VARIANTS.quiet} min-h-11! px-3! text-[0.875rem]`
const NOTE = 'text-[0.875rem] leading-snug text-muted text-pretty'
const TITLE = 'text-[0.9375rem] font-medium leading-6'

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
      smooth(() => {
        setKey(made.key)
        setCreatedAt(made.created_at)
      })
    })

  const remove = () =>
    change(async () => {
      await api.removeAgentKey()
      smooth(() => {
        setKey('')
        setCreatedAt(null)
      })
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
    <p role="status" className="text-[0.875rem] font-medium leading-snug empty:hidden">
      {copied.name === name && copied.note}
    </p>
  )

  const summary = 'min-h-11 cursor-pointer py-2.5 text-[0.9375rem] font-medium leading-6'

  const block = ([name, text]: [string, string]) => (
    <div key={name}>
      <div className="rounded-[10px] bg-foil">
        <div className="flex min-h-11 items-center justify-between gap-2 pl-3">
          <span className="text-[0.875rem] font-medium">{name}</span>
          {key && (
            <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem] hover:bg-line!" aria-label={`Copy ${name}`} onClick={() => void copy(name, text)}>
              <Copy size={16} aria-hidden />
              Copy
            </Button>
          )}
        </div>
        <pre className="select-all overflow-x-auto whitespace-pre px-3 pb-2 text-[0.875rem] leading-snug sm:whitespace-pre-wrap sm:break-all">{text}</pre>
      </div>
      {status(name)}
    </div>
  )

  // step 1: get a key, or say what became of it
  let action
  if (!signedIn) {
    action = (
      <a href="/" className={`${BUTTON_CLASS} w-full sm:w-auto ${VARIANTS.primary}`}>
        Sign up to get your key
      </a>
    )
  } else if (createdAt === undefined) {
    action = error ? (
      <Button variant="secondary" onClick={load}>
        Try again
      </Button>
    ) : (
      <p role="status" className={NOTE}>
        Loading…
      </p>
    )
  } else if (createdAt === null) {
    action = (
      <Button className="w-full sm:w-auto" autoFocus={confirming === false} disabled={busy} onClick={() => void create()}>
        {busy ? 'Making…' : 'Make my key'}
      </Button>
    )
  } else if (key) {
    action = (
      <p role="alert" className="text-[0.875rem] font-medium leading-snug text-pretty">
        Your key is filled in below. Copy it now, we can't show it again.
      </p>
    )
  } else {
    action = (
      <p className={NOTE}>
        You made a key on {parseStamp(createdAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })}. We can't show it again. To fill it in here, make a new one.
      </p>
    )
  }

  const number = (n: number) => (
    <span aria-hidden className="w-4 shrink-0 text-[0.875rem] leading-6 text-muted tabular-nums">
      {n}
    </span>
  )
  const step = 'flex gap-2 px-4 py-3 sm:px-6 sm:py-4'

  return (
    <main className="mx-auto max-w-2xl px-4 pb-3 pt-1 sm:px-6 sm:pt-3">
      <div className="flex items-center justify-between gap-x-3">
        <Brand />
        <a href="/" className={`${QUIET} -mr-3`}>
          {signedIn ? 'Home' : 'Sign up'}
        </a>
      </div>

      <h1 className="mt-2 text-2xl font-semibold leading-tight text-balance lg:text-[1.75rem]">Connect your AI agent</h1>
      <p className={`mt-1 ${NOTE} max-sm:[main:has(details[open])_&]:hidden`}>Ask Claude Code or Codex how the calls went, or change the schedule.</p>

      <Panel className="main-panel mt-3">
        <ol className="divide-y divide-line">
          <li className={step}>
            {number(1)}
            <div className="min-w-0 flex-1 space-y-2">
              <h2 className={TITLE}>Get your key</h2>
              {error && <Banner>{error}</Banner>}
              {action}
              {createdAt &&
                (confirming ? (
                  <div role="group" aria-label="Make a new key" className="space-y-2">
                    <p className="text-[0.875rem] leading-snug">The old key will stop working. Make a new one?</p>
                    <div className="flex flex-wrap gap-2">
                      <Button variant="strong" className="flex-1" disabled={busy} onClick={() => void create()}>
                        {busy ? 'Making…' : 'Yes, make it'}
                      </Button>
                      <Button variant="secondary" className="flex-1" autoFocus disabled={busy} onClick={() => smooth(() => setConfirming(false))}>
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="-mx-3 flex flex-wrap gap-1">
                    <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem]" autoFocus={confirming === false} disabled={busy} onClick={() => smooth(() => setConfirming(true))}>
                      Make a new key
                    </Button>
                    <Button variant="danger" className="min-h-11! px-3! text-[0.875rem]" disabled={busy} onClick={() => void remove().then(() => setConfirming(false))}>
                      Remove key
                    </Button>
                  </div>
                ))}
            </div>
          </li>

          <li className={step}>
            {number(2)}
            {/* opening "by hand" puts the prompt away, so the page still fits */}
            <div className="min-w-0 flex-1 space-y-2 [&:has(details[open])>.prompt]:hidden">
              <h2 className={TITLE}>Paste this into your agent</h2>
              <div className="prompt rounded-[10px] bg-foil">
                {key && (
                  <div className="flex justify-end p-1 pb-0">
                    <Button variant="quiet" autoFocus className="min-h-11! px-3! text-[0.875rem] hover:bg-line!" onClick={() => void copy('prompt', agentPrompt(key))}>
                      <Copy size={16} aria-hidden />
                      Copy
                    </Button>
                  </div>
                )}
                <pre tabIndex={0} aria-label="Set-up prompt" className={`h-20 select-all overflow-auto whitespace-pre-wrap p-3 text-[0.875rem] leading-snug wrap-anywhere ${key ? 'pt-0' : ''} max-sm:[mask-image:linear-gradient(black_55%,transparent)] sm:h-auto sm:max-h-[28dvh]`}>
                  {agentPrompt(key || 'YOUR_KEY')}
                </pre>
              </div>
              {status('prompt')}
              <p className={NOTE}>Anyone with your key can see your family's medicines and answers and start calls. Keep it private.</p>
              <details>
                <summary className={summary}>Or do it by hand</summary>
                <div className="space-y-2">
                  {key && block(['Key', key])}
                  <p className={NOTE}>Run this in a terminal on the computer where you use your agent.</p>
                  <fieldset>
                    <legend className="sr-only">Which agent do you use?</legend>
                    <div className="inline-flex max-w-full rounded-[10px] bg-foil p-0.5">
                      {AGENTS.map((name) => (
                        <label key={name} className="grid min-h-11 cursor-pointer place-items-center rounded-lg px-3 text-center text-[0.875rem] font-medium text-muted has-checked:bg-white has-checked:text-ink has-checked:shadow-panel has-focus-visible:outline-2 has-focus-visible:outline-ink">
                          <input type="radio" name="agent" className="sr-only" checked={agent === name} onChange={() => smooth(() => setAgent(name))} />
                          {name}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                  {agent === 'Other' && <p className={NOTE}>Add these in your agent's MCP settings. It needs to support remote MCP servers (Streamable HTTP) with a custom header.</p>}
                  {steps(agent, key || 'YOUR_KEY').map(block)}
                  {agent === 'Codex' && <p className={NOTE}>Codex reads the key from DOSE_CALL_KEY each time it starts. To keep it after you close the terminal, add the first line to your shell profile (such as ~/.bashrc or ~/.zshrc).</p>}
                </div>
              </details>
            </div>
          </li>

          <li className={step}>
            {number(3)}
            <details className="min-w-0 flex-1">
              <summary className={`${summary} -my-2.5`}>Then ask it</summary>
              <ul className="mt-2 space-y-1 text-[0.9375rem]">
                {ASK.map((question) => (
                  <li key={question}>{question}</li>
                ))}
              </ul>
              <p className={`mt-2 ${NOTE}`}>"Call Ma now" rings them for real, within your usual daily limit. Your agent can't see or change the phone number. Claude's website and phone app aren't supported yet.</p>
            </details>
          </li>
        </ol>
      </Panel>
    </main>
  )
}
