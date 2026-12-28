import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { api, ApiError, type Usage } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import Field from '../ui/Field'
import Panel from '../ui/Panel'
import { parseStamp } from '../ui/format'

const KEY = 'dose-call-admin-key'

const COLUMNS = ['Joined', 'Last seen', 'Region', 'Device', 'From', 'Logins', 'Prescriptions', 'Phone calls', 'AI agent uses', 'Notes', 'Language', 'Phone', 'People']

const COUNTS = new Set(['Logins', 'Prescriptions', 'Phone calls', 'AI agent uses', 'Notes', 'People'])
const HEAD = 'sticky top-0 border-b border-line bg-white py-2 font-normal'

function when(stamp: string | null) {
  if (!stamp) return '—'
  const date = parseStamp(stamp)
  return Number.isNaN(date.getTime()) ? stamp : date.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
}

/** The owner's view of who uses Dose Call. Reached only by typing /admin, and opened only by the admin key. */
export default function AdminPage() {
  const [key, setKey] = useState(() => sessionStorage.getItem(KEY) ?? '')
  const [typed, setTyped] = useState('')
  const [usage, setUsage] = useState<Usage | null>(null)
  const [error, setError] = useState('')

  const load = useCallback((adminKey: string) => {
    api.usage(adminKey).then(
      (result) => {
        sessionStorage.setItem(KEY, adminKey)
        setKey(adminKey)
        setUsage(result)
        setError('')
      },
      ({ status, message }: ApiError) => {
        if (status === 403 || status === 404) {
          sessionStorage.removeItem(KEY)
          setKey('')
          setUsage(null)
        }
        setError(status === 403 ? 'That key is not right.' : status === 404 ? 'The usage page is switched off on this server.' : message)
      },
    )
  }, [])

  useEffect(() => {
    const saved = sessionStorage.getItem(KEY)
    if (saved) load(saved)
  }, [load])

  function open(event: FormEvent) {
    event.preventDefault()
    if (typed.trim()) load(typed.trim())
    else setError('Type the admin key.')
  }

  function forget() {
    sessionStorage.removeItem(KEY)
    setKey('')
    setTyped('')
    setUsage(null)
  }

  return (
    <main className="mx-auto flex h-dvh max-w-6xl flex-col gap-3 px-4 py-3 sm:px-6 sm:py-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold leading-tight">Usage</h1>
        {key && (
          <div className="-mr-3 flex gap-1">
            <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem]" onClick={() => load(key)}>
              Refresh
            </Button>
            <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem]" onClick={forget}>
              Forget key
            </Button>
          </div>
        )}
      </header>

      {!key ? (
        <Panel className="mx-auto w-full max-w-sm p-4 sm:p-6">
          <form onSubmit={open} noValidate className="space-y-4">
            <Field label="Admin key" error={error}>
              {(control) => <input {...control} type="password" autoComplete="off" value={typed} onChange={(e) => setTyped(e.target.value)} />}
            </Field>
            <Button type="submit" className="w-full">
              Show usage
            </Button>
          </form>
        </Panel>
      ) : (
        <>
          {error && <Banner>{error}</Banner>}
          {!usage ? !error && <p role="status">Loading…</p> : <Report usage={usage} />}
        </>
      )}
    </main>
  )
}

function Report({ usage: { totals, limits, accounts, recent } }: { usage: Usage }) {
  const stats: [string, string | number][] = [
    ['Accounts', totals.accounts],
    ['Sample families', totals.guests ?? 0],
    ['Active today', totals.active_today],
    ['Phone calls today', `${totals.phone_calls_today} of ${limits.phone_calls_per_day}`],
    ['Sample calls today', totals.browser_calls_today],
    ['Prescriptions today', totals.prescriptions_today],
  ]
  return (
    <>
      <Panel className="shrink-0 p-4 sm:px-6">
        <dl className="grid grid-cols-3 gap-x-4 gap-y-3 lg:grid-cols-6">
          {stats.map(([label, value]) => (
            <div key={label} className="flex flex-col-reverse justify-end">
              <dt className="text-[0.875rem] leading-tight text-muted">{label}</dt>
              <dd className="text-xl font-medium tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      </Panel>

      <Panel className="flex min-h-0 flex-[3] flex-col">
        <h2 className="px-4 py-3 text-[0.9375rem] font-medium sm:px-6">Accounts</h2>
        {accounts.length === 0 ? (
          <p className="px-4 pb-4 text-[0.875rem] text-muted sm:px-6">No accounts yet.</p>
        ) : (
          <div className="min-h-0 overflow-auto rounded-b-2xl" tabIndex={0} role="region" aria-label="Accounts table">
            <table className="w-full text-left text-[0.875rem] tabular-nums">
              <thead className="text-muted">
                <tr className="whitespace-nowrap">
                  <th scope="col" className={`${HEAD} left-0 z-10 pl-4 pr-3 sm:pl-6`}>
                    Username
                  </th>
                  {COLUMNS.map((column) => (
                    <th key={column} scope="col" className={`${HEAD} px-3 ${COUNTS.has(column) ? 'text-right' : ''}`}>
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {accounts.map((a) => (
                  <tr key={a.username} className="whitespace-nowrap">
                    <th scope="row" className="sticky left-0 bg-white py-2 pl-4 pr-3 font-medium sm:pl-6">
                      {/* a 24-letter name wraps on a phone, so the other columns stay reachable */}
                      <span className="block w-max max-w-32 whitespace-normal break-all sm:max-w-none">{a.username}</span>
                      {a.guest && <span className="block font-normal text-muted">guest</span>}
                    </th>
                    {[when(a.joined_at), when(a.last_seen_at), a.region, a.device, a.from, a.logins, a.prescriptions, a.phone_calls, a.agent_uses ?? null, a.notes ?? null, a.parent_lang, a.phone_masked, a.people ?? null].map((value, i) => (
                      <td key={COLUMNS[i]} className={`px-3 py-2 ${COUNTS.has(COLUMNS[i]) ? 'text-right' : ''}`}>
                        {value === null || value === '' ? '—' : value}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel className="flex min-h-0 flex-[2] flex-col">
        <h2 className="px-4 py-3 text-[0.9375rem] font-medium sm:px-6">Recent activity</h2>
        {recent.length === 0 ? (
          <p className="px-4 pb-4 text-[0.875rem] text-muted sm:px-6">Nothing yet.</p>
        ) : (
          <ul tabIndex={0} aria-label="Recent activity" className="min-h-0 divide-y divide-line overflow-y-auto px-4 text-[0.875rem] sm:px-6">
            {recent.map((row, i) => (
              <li key={i} className="flex flex-wrap items-baseline justify-between gap-x-3 py-2">
                <span>
                  <span className="break-all font-medium">{row.username}</span> {row.action.replaceAll('_', ' ')}
                </span>
                <span className="text-muted tabular-nums">{[when(row.at), row.region, row.device].filter(Boolean).join(' · ')}</span>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </>
  )
}
