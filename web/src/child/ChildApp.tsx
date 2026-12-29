import { useEffect, useState } from 'react'

import AccountMenu from '../account/AccountMenu'
import { api, isGuest, setPerson, type Setup } from '../api'
import Banner from '../ui/Banner'
import Brand from '../ui/Brand'
import Button from '../ui/Button'
import Panel from '../ui/Panel'
import { smooth } from '../ui/smooth'
import { devView } from './devView'
import Home from './Home'
import PeopleRow, { UrgentElsewhere } from './PeopleRow'
import SetupFlow from './setup/SetupFlow'
import { usePeople } from './usePeople'
import { useSetup } from './useSetup'
import { urgentElsewhere } from './useUrgent'

const LAST = 'dose-call-person' // who was looked at last

export default function ChildApp() {
  const { people, max, error: peopleError, refresh, change } = usePeople()
  const [chosen, setChosen] = useState(() => localStorage.getItem(LAST) ?? '')
  // someone removed (here or elsewhere) gives way to the first
  const who = people ? ((people.find((person) => person.id === chosen) ?? people[0])?.id ?? '1') : ''
  setPerson(who) // during render, so it is right before any child asks for anything
  const { setup, keep, forget, languages, error: setupError, reload } = useSetup(
    who,
    (people ?? []).filter((person) => person.set_up && person.id !== who).map((person) => person.id),
  )
  const [adding, setAdding] = useState(false)
  const [justSetUp, setJustSetUp] = useState('') // the person just set up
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
  const other = people?.find((person) => person.id !== who && person.set_up)
  const error = setupError || (people ? '' : peopleError)

  function pick(id: string) {
    setPerson(id)
    localStorage.setItem(LAST, id)
    setChosen(id)
    setEditing(false)
    setMessagesOpen(false)
  }

  function close() {
    setAdding(false)
    setEditing(false)
    window.scrollTo(0, 0)
  }

  function finish(saved: Setup) {
    const id = saved.person ?? who
    const name = saved.parent_name
    const relation = saved.relation ?? 'other'
    keep(id, saved)
    change((all) =>
      all.some((person) => person.id === id)
        ? all.map((person) => (person.id === id ? { ...person, name, relation, set_up: true } : person))
        : [...all, { id, name, relation, set_up: true, live: false, urgent: null, today: null }],
    )
    setJustSetUp(adding || firstRun ? id : '')
    pick(id)
    close()
    void refresh()
  }

  async function remove() {
    await api.removePerson(who)
    forget(who)
    change((all) => all.filter((person) => person.id !== who))
    pick(other?.id ?? '')
    close()
    void refresh()
  }

  const inSetup = setup !== null && (adding || firstRun || editing)
  const elsewhere = people && urgentElsewhere(people, who)

  return (
    <div className={`mx-auto flex w-full flex-col gap-3 px-3 pt-1 sm:px-6 sm:pt-3 ${inSetup ? 'h-dvh max-w-[36rem] pb-2' : `min-h-full max-w-[36rem] pb-3 lg:max-w-[73rem] lg:pb-6 ${setup ? 'lg:h-dvh lg:min-h-[40rem]' : ''}`}`}>
      <div className="flex flex-wrap items-center justify-between gap-x-3 px-1 lg:px-0">
        <Brand />
        {people && !inSetup && people.some((person) => person.set_up) && <PeopleRow people={people} max={max} current={who} onPick={pick} onAdd={() => smooth(() => setAdding(true))} />}
        <AccountMenu
          onEdit={setup && !inSetup ? () => smooth(() => setEditing(true)) : undefined}
          onMessages={setup && !inSetup ? () => setMessagesOpen(true) : undefined}
          phone={isGuest || phoneCalls === false ? { href: `/parent?person=${who || '1'}`, name: setup?.parent_name ?? '' } : undefined}
        />
      </div>

      {keyMissing && (
        <Banner tone="warning">
          Calls and photo reading are switched off: the server has no Sarvam key. Add <code className="font-medium">SARVAM_API_KEY</code> and restart it.
        </Banner>
      )}

      {setup === null ? (
        error ? (
          <Banner>
            <p>{error}</p>
            <Button variant="secondary" className="mt-3" onClick={() => (void refresh(), reload())}>
              Try again
            </Button>
          </Banner>
        ) : (
          // the shape of what is coming, so switching people does not blank the page
          <div role="status" className="flex flex-col gap-3 lg:flex-row lg:gap-4">
            <span className="sr-only">Loading…</span>
            <Panel className="h-48 lg:h-84 lg:w-[22.5rem]" />
            <Panel className="h-64 lg:h-84 lg:flex-1" />
            <Panel className="h-14 lg:hidden" />
          </div>
        )
      ) : inSetup ? (
        <div className="flex min-h-0 flex-1 flex-col">
          <SetupFlow
            key={adding ? 'new' : who}
            // your own name and number are the same whoever is called
            saved={adding ? { child_name: setup.child_name, child_phone: setup.child_phone, parent_name: '', phone: '', lang: setup.lang, medicines: [], setup_saved_at: null } : setup}
            adding={adding}
            languages={languages}
            phoneCalls={phoneCalls}
            onSaved={(saved) => smooth(() => finish(saved))}
            // someone with nothing saved yet can still be left for another
            onCancel={adding || !firstRun ? () => smooth(close) : other ? () => smooth(() => pick(other.id)) : undefined}
            onRemove={!adding && people && people.length > 1 ? remove : undefined}
          />
        </div>
      ) : (
        <>
          {isGuest && (
            <p className="px-1 text-[0.875rem] leading-snug text-muted text-pretty">
              Sample family. Tap {setup.parent_name.length > 10 ? 'Call now' : `Call ${setup.parent_name} now`}, answer as {setup.parent_name}, and see the answer here.{' '}
              <button type="button" onClick={() => void api.logOut()} className="-my-3 min-h-11 min-w-11 cursor-pointer font-medium text-ink underline underline-offset-4 decoration-edge">
                Sign up
              </button>
            </p>
          )}
          {elsewhere && <UrgentElsewhere person={elsewhere} onPick={pick} />}
          <Home key={who} crowded={Boolean(elsewhere)} setup={setup} phoneCalls={phoneCalls} justSetUp={justSetUp === who} onEdit={() => smooth(() => setEditing(true))} onStopped={(stopped) => keep(who, { ...setup, stopped })} messagesOpen={messagesOpen} onMessagesClose={() => setMessagesOpen(false)} />
        </>
      )}
    </div>
  )
}
