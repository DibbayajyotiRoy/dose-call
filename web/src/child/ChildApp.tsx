import { useEffect, useState } from 'react'

import AccountMenu from '../account/AccountMenu'
import { api, type Setup } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Button from '../ui/Button'
import { devView } from './devView'
import Home from './Home'
import SetupFlow from './setup/SetupFlow'
import { useSetup } from './useSetup'

export default function ChildApp() {
  const { setup, setSetup, languages, error, reload } = useSetup()
  const [justSetUp, setJustSetUp] = useState(false)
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
    setJustSetUp(Boolean(firstRun))
    setSetup(saved)
    setEditing(false)
    window.scrollTo(0, 0)
  }

  return (
    <div className="mx-auto flex min-h-full max-w-[45rem] flex-col gap-5 px-4 pb-8 pt-4 sm:px-6 sm:pt-8">
      <div className="flex items-center justify-between gap-3">
        <Brand />
        <AccountMenu />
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
        <Home setup={setup} phoneCalls={phoneCalls} justSetUp={justSetUp} onEdit={() => setEditing(true)} />
      )}

    </div>
  )
}
