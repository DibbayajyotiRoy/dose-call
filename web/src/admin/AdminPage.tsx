import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { api, ApiError, type Usage } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import Field from '../ui/Field'
import { parseStamp } from '../ui/format'

const KEY = 'dose-call-admin-key'

const COLUMNS = ['Joined', 'Last seen', 'Region', 'Device', 'From', 'Logins', 'Prescriptions', 'Phone calls', 'Browser calls', 'AI agent uses', 'Notes', 'Language', 'Phone', 'People']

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
    <main className="mx-auto max-w-5xl space-y-5 px-4 py-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-bold">Usage</h1>
        {key && (
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => load(key)}>
              Refresh
            </Button>
            <Button variant="quiet" onClick={forget}>
              Forget key
            </Button>
          </div>
        )}
      </header>

      {!key ? (
        <div>
          <form onSubmit={open} noValidate className="mx-auto max-w-sm space-y-4">
            <Field label="Admin key" error={error}>
              {(control) => <input {...control} type="password" autoComplete="off" value={typed} onChange={(e) => setTyped(e.target.value)} />}
            </Field>
            <Button type="submit" className="w-full">
              Show usage
            </Button>
          </form>
        </div>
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
    ['Browser calls today', totals.browser_calls_today],
    ['Prescriptions today', totals.prescriptions_today],
  ]
  return (
    <>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 border-y border-line py-4 sm:grid-cols-3 lg:grid-cols-6">
        {stats.map(([label, value]) => (
          <div key={label} className="flex flex-col-reverse justify-end">
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="text-2xl font-bold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>

      <section>
        <h2 className="mb-2 text-xl font-bold">Accounts</h2>
        {accounts.length === 0 ? (
          <p className="text-muted">No accounts yet.</p>
        ) : (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Accounts table">
            <table className="w-full text-left text-sm tabular-nums">
              <thead className="text-muted">
                <tr className="whitespace-nowrap">
                  <th scope="col" className="sticky left-0 bg-white py-2 pr-3 font-semibold">
                    Username
                  </th>
                  {COLUMNS.map((column) => (
                    <th key={column} scope="col" className="px-3 py-2 font-semibold">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {accounts.map((a) => (
                  <tr key={a.username} className="whitespace-nowrap">
                    <th scope="row" className="sticky left-0 bg-white py-2 pr-3 font-semibold">
                      {/* a 24-letter name wraps on a phone, so the other columns stay reachable */}
                      <span className="block w-max max-w-32 whitespace-normal break-all sm:max-w-none">{a.username}</span>
                      {a.guest && <span className="block font-normal text-muted">guest</span>}
                    </th>
                    {[when(a.joined_at), when(a.last_seen_at), a.region, a.device, a.from, a.logins, a.prescriptions, a.phone_calls, a.browser_calls, a.agent_uses ?? null, a.notes ?? null, a.parent_lang, a.phone_masked, a.people ?? null].map((value, i) => (
                      <td key={COLUMNS[i]} className="px-3 py-2">
                        {value === null || value === '' ? '—' : value}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <h2 className="mb-2 text-xl font-bold">Recent activity</h2>
        {recent.length === 0 ? (
          <p className="text-muted">Nothing yet.</p>
        ) : (
          <ul className="divide-y divide-line text-sm">
            {recent.map((row, i) => (
              <li key={i} className="py-2">
                <span className="break-all font-semibold">{row.username}</span> {row.action.replaceAll('_', ' ')}
                <span className="block text-muted tabular-nums">{[when(row.at), row.region, row.device].filter(Boolean).join(' · ')}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  )
}
