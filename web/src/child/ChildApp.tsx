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
  const [messagesOpen, setMessagesOpen] = useState(false)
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

  const inSetup = setup !== null && (firstRun || editing)

  return (
    <div className={`mx-auto flex w-full flex-col gap-3 px-4 pt-1 sm:px-6 sm:pt-3 ${inSetup ? 'h-dvh max-w-[36rem] pb-2' : 'min-h-full max-w-[36rem] pb-3 md:max-w-6xl'}`}>
      <div className="flex flex-wrap items-center justify-between gap-x-3 border-b border-line">
        <Brand />
        <AccountMenu onEdit={setup && !inSetup ? () => setEditing(true) : undefined} onMessages={setup && !inSetup ? () => setMessagesOpen(true) : undefined} />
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
        <div className="flex min-h-0 flex-1 flex-col">
          <SetupFlow saved={setup} languages={languages} phoneCalls={phoneCalls} onSaved={finish} onCancel={firstRun ? undefined : () => setEditing(false)} />
        </div>
      ) : (
        <Home setup={setup} phoneCalls={phoneCalls} justSetUp={justSetUp} onEdit={() => setEditing(true)} messagesOpen={messagesOpen} onMessagesClose={() => setMessagesOpen(false)} />
      )}

    </div>
  )
}
