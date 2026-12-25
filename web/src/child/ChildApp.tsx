import { HeartPulse } from 'lucide-react'
import { useEffect, useState } from 'react'

import { api, type Setup } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import { devView } from './devView'
import Home from './Home'
import SetupFlow from './setup/SetupFlow'
import { useSetup } from './useSetup'

export default function ChildApp() {
  const { setup, setSetup, languages, error, reload } = useSetup()
  const [editing, setEditing] = useState(devView === 'schedule' || devView === 'contact')
  const [keyMissing, setKeyMissing] = useState(false)
  const [phoneCalls, setPhoneCalls] = useState<boolean | null>(null)

  useEffect(() => {
    api.health().then(
      (health) => {
        setKeyMissing(!health.sarvam_key)
        setPhoneCalls(health.phone)
      },
      () => {}, // an unreachable server already shows its own error
    )
  }, [])

  const firstRun = setup !== null && (setup.medicines.length === 0 || devView === 'first')

  function finish(saved: Setup) {
    setSetup(saved)
    setEditing(false)
    window.scrollTo(0, 0)
  }

  return (
    <div className="mx-auto flex min-h-full max-w-[45rem] flex-col gap-5 px-4 pb-8 pt-4 sm:px-6 sm:pt-8">
      <div className="flex items-center gap-2.5">
        <span className="grid size-10 place-items-center rounded-xl bg-brand text-white">
          <HeartPulse size={22} aria-hidden />
        </span>
        <span className="text-xl font-bold tracking-tight">Dose Call</span>
      </div>

      {keyMissing && (
        <Banner tone="warning">
          Calls and photo reading are switched off: the server has no Sarvam key. Add <code className="font-semibold">SARVAM_API_KEY</code> and restart it.
        </Banner>
      )}

      {setup === null ? (
        error ? (
          <Banner>
            <p>{error}</p>
            <Button variant="secondary" className="mt-3" onClick={reload}>
              Try again
            </Button>
          </Banner>
        ) : (
          <p role="status" className="py-16 text-center text-muted">
            Loading…
          </p>
        )
      ) : firstRun || editing ? (
        <SetupFlow saved={setup} languages={languages} phoneCalls={phoneCalls} onSaved={finish} onCancel={firstRun ? undefined : () => setEditing(false)} />
      ) : (
        <Home setup={setup} onEdit={() => setEditing(true)} />
      )}

      <footer className="mt-auto flex flex-wrap justify-center gap-x-2 pt-4 text-sm">
        <a href="/parent" target="_blank" rel="noopener" className="inline-flex min-h-12 items-center px-3 font-semibold text-brand-strong underline-offset-4 hover:underline">
          Open the parent's phone
        </a>
        <a href="/debug" className="inline-flex min-h-12 items-center px-3 text-muted underline-offset-4 hover:underline">
          Debug
        </a>
      </footer>
    </div>
  )
}
