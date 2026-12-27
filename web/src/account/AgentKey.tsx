import { Copy } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'

import { api, MCP_URL } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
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

/** A key for Claude Code, Codex and the like. The key itself lives only in this component: closing the sheet forgets it. */
export default function AgentKey() {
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

  useEffect(load, [load])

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
        <Button variant="quiet" autoFocus={focus} aria-label={`Copy ${name}`} onClick={() => void copy(name, text)}>
          <Copy size={18} aria-hidden />
          Copy
        </Button>
      </div>
      <pre className="select-all whitespace-pre-wrap break-all rounded-xl bg-surface p-3 text-sm ring-1 ring-inset ring-line">{text}</pre>
      <p role="status" className="mt-1.5 text-sm font-semibold text-brand-strong empty:hidden">
        {copied.name === name && copied.note}
      </p>
    </div>
  )

  return (
    <section aria-labelledby="agent-key-title" className="space-y-3 border-y border-line py-4">
      <h3 id="agent-key-title" className="font-bold">
        Connect your AI agent
      </h3>
      <p className="text-pretty">Ask Claude Code or Codex how your parent is doing, change medicine times, or start a call.</p>
      {error && <Banner>{error}</Banner>}

      {createdAt === undefined ? (
        error ? (
          <Button variant="secondary" className="w-full" onClick={load}>
            Try again
          </Button>
        ) : (
          <p role="status">Loading…</p>
        )
      ) : createdAt === null ? (
        <Button variant="soft" className="w-full" autoFocus={confirming === false} disabled={busy} onClick={() => void create()}>
          {busy ? 'Creating…' : 'Create a key'}
        </Button>
      ) : (
        <>
          <p className="text-sm text-muted">Key created on {parseStamp(createdAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })}</p>

          {key && (
            <div className="space-y-3">
              <Banner tone="warning">Copy it now. We can't show it again.</Banner>
              {block(['Key', key], true)}
              <fieldset>
                <legend className="mb-1.5 text-sm font-semibold">Set up in</legend>
                <div className="flex gap-1 rounded-2xl bg-line/60 p-1">
                  {AGENTS.map((name) => (
                    <label key={name} className="grid min-h-11 flex-1 cursor-pointer place-items-center rounded-xl px-1 text-center text-sm font-semibold has-checked:bg-surface has-focus-visible:outline-3 has-focus-visible:outline-amber-500">
                      <input type="radio" name="agent" className="sr-only" checked={agent === name} onChange={() => setAgent(name)} />
                      {name}
                    </label>
                  ))}
                </div>
              </fieldset>
              {steps(agent, key).map((step) => block(step))}
              {agent === 'Codex' && <p className="text-pretty text-sm text-muted">Codex reads the key from DOSE_CALL_KEY each time it starts. To keep it after you close the terminal, add the first line to your shell profile (such as ~/.bashrc or ~/.zshrc).</p>}
            </div>
          )}
          <p className="text-pretty text-sm text-muted">Anyone with this key can see your parent's medicines and answers and start calls, so keep it private.</p>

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
    </section>
  )
}
