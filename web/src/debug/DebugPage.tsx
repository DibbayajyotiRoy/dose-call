import { useState } from 'react'

import { api, type Metrics } from '../api'
import Banner from '../ui/Banner'
import { usePolling } from '../ui/usePolling'
import PhoneSetup from './PhoneSetup'
import RecentCalls from './RecentCalls'
import RecentErrors from './RecentErrors'
import StepTable from './StepTable'

const POLL_MS = 5000

export default function DebugPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [error, setError] = useState('')

  usePolling(
    () =>
      api.metrics().then(
        (result) => {
          setMetrics(result)
          setError('')
        },
        (failure: Error) => setError(failure.message),
      ),
    POLL_MS,
  )

  return (
    <main className="mx-auto max-w-4xl space-y-5 px-4 py-6">
      <header className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Debug</h1>
        <a href="/" className="inline-flex min-h-11 items-center rounded-[10px] px-3 text-[0.875rem] font-medium text-muted hover:bg-foil hover:text-ink">
          Back to the app
        </a>
      </header>
      {error && <Banner>{error}</Banner>}
      {!metrics ? (
        !error && <p role="status">Loading…</p>
      ) : (
        <>
          <PhoneSetup />
          <section className="border-t border-line pt-4">
            <h2 className="mb-2 text-[0.9375rem] font-medium">Speed by step (ms)</h2>
            <StepTable steps={metrics.steps} />
          </section>
          <section className="border-t border-line pt-4">
            <h2 className="mb-2 text-[0.9375rem] font-medium">Recent errors</h2>
            <RecentErrors errors={metrics.recent_errors} />
          </section>
          <section className="border-t border-line pt-4">
            <h2 className="mb-2 text-[0.9375rem] font-medium">Recent calls</h2>
            <RecentCalls calls={metrics.recent_calls} />
          </section>
        </>
      )}
    </main>
  )
}
