import { ChevronLeft, X } from 'lucide-react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'

import { api, isGuest, type Language, type Medicine, type Setup } from '../../api'
import Banner from '../../ui/Banner'
import Button from '../../ui/Button'
import Panel from '../../ui/Panel'
import Sheet from '../../ui/Sheet'
import { devView } from '../devView'
import ContactStep from './ContactStep'
import { blankMedicine, cleanMedicine, contactErrors, toDraft, withCountryCode } from './draft'
import PrescriptionStep from './PrescriptionStep'
import Progress from './Progress'
import ScheduleStep from './ScheduleStep'

interface Props {
  saved: Setup
  languages: Language[]
  phoneCalls: boolean | null
  onSaved: (setup: Setup) => void
  adding?: boolean // a new person, who exists only once saved
  onRemove?: () => Promise<void> // absent for a new person and for the only one
  onCancel?: () => void // absent on first run: there is nowhere to go back to
}

const WHO = 0
const PRESCRIPTION = 1
const CHECK = 2

const DEV_STEPS: Record<string, number> = { first: WHO, contact: WHO, schedule: CHECK }

/** Three short steps: who to call, the prescription, a check. All of it is saved at the end. */
export default function SetupFlow({ saved, languages, phoneCalls, onSaved, onCancel, adding, onRemove }: Props) {
  const [step, setStep] = useState(() => DEV_STEPS[devView ?? ''] ?? (saved.medicines.length > 0 && (saved.phone || isGuest || !phoneCalls) ? CHECK : WHO))
  const [medicines, setMedicines] = useState(() => (devView === 'first' ? [] : saved.medicines.map(toDraft)))
  const [contact, setContact] = useState({ relation: saved.parent_name ? saved.relation : undefined, child_name: saved.child_name, parent_name: saved.parent_name, phone: saved.phone, child_phone: saved.child_phone ?? '', consent: saved.phone !== '', lang: saved.lang || languages[0]?.code || 'hi-IN' })
  const [checkContact, setCheckContact] = useState(false) // show what is wrong with the contact
  const [refused, setRefused] = useState('') // the server's words about the child's number
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [removing, setRemoving] = useState<'ask' | 'busy' | null>(null)
  const [removeError, setRemoveError] = useState('')
  const reduced = useReducedMotion()
  const name = contact.parent_name.trim()

  function go(next: number) {
    setError('')
    setStep(next)
    window.scrollTo(0, 0)
  }

  function review(found: Medicine[]) {
    setMedicines(found.map(toDraft))
    go(CHECK)
  }

  function byHand() {
    if (medicines.length === 0) setMedicines([blankMedicine()])
    go(CHECK)
  }

  async function save() {
    const wrong = contactErrors(contact.child_name, contact.parent_name, contact.phone, contact.consent, phoneCalls, contact.child_phone)
    if (adding && !contact.relation) wrong.relation = 'Pick who they are.'
    if (Object.keys(wrong).length > 0) {
      setCheckContact(true)
      return go(WHO)
    }
    setSaving(true)
    setError('')
    const phone = withCountryCode(contact.phone)
    try {
      onSaved(await api.saveSetup({ ...contact, child_name: contact.child_name.trim(), parent_name: name, phone, child_phone: phone ? contact.child_phone.trim() : '', consent: contact.consent && phone !== '', medicines: medicines.map(cleanMedicine) }, adding))
    } catch (failure) {
      const { message } = failure as Error
      setSaving(false)
      if (!message.startsWith('Your number')) return setError(message)
      setRefused(message)
      setCheckContact(true)
      go(WHO)
    }
  }

  async function remove() {
    setRemoving('busy')
    setRemoveError('')
    try {
      await onRemove!()
    } catch (failure) {
      setRemoveError((failure as Error).message)
      setRemoving('ask')
    }
  }

  return (
    <main className="flex min-h-0 flex-1 flex-col gap-3">
      <div className="flex items-start gap-2">
        {step > WHO && (
          <button type="button" onClick={() => go(step - 1)} className="-ml-2 flex min-h-11 shrink-0 cursor-pointer items-center gap-0.5 rounded-[10px] pl-1 pr-2 text-[0.875rem] font-medium text-muted hover:bg-foil hover:text-ink">
            <ChevronLeft size={18} aria-hidden />
            Back
          </button>
        )}
        <Progress step={step} />
        {onCancel && (
          <button type="button" onClick={onCancel} aria-label="Close without saving" className="-mr-2 grid size-11 shrink-0 cursor-pointer place-items-center rounded-[10px] text-muted hover:bg-foil hover:text-ink">
            <X size={18} aria-hidden />
          </button>
        )}
      </div>

      <Panel className="flex min-h-0 flex-col overflow-hidden">
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={step}
          className="flex min-h-0 flex-col"
          initial={{ opacity: 0, x: reduced ? 0 : 24 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: reduced ? 0 : -24 }}
          transition={{ duration: 0.18 }}
        >
          {step === WHO && (
            <ContactStep
              contact={contact}
              languages={languages}
              phoneCalls={phoneCalls}
              checkNow={checkContact}
              refused={refused}
              adding={adding}
              onChange={(next) => {
                setRefused('')
                setContact(next)
              }}
              // someone editing has medicines already: straight back to the check
              onNext={() => go(medicines.length > 0 ? CHECK : PRESCRIPTION)}
            />
          )}
          {step === PRESCRIPTION && <PrescriptionStep onRead={review} onByHand={byHand} />}
          {step === CHECK && (
            <ScheduleStep
              medicines={medicines}
              parent={name || 'them'}
              phone={contact.phone.trim()}
              saveLabel={onCancel && !adding ? 'Save changes' : name.length > 10 ? 'Save and start calling' : `Save and start calling ${name}`}
              saving={saving}
              error={error}
              onChange={setMedicines}
              onDone={save}
              onRescan={() => go(PRESCRIPTION)}
              onEditContact={() => go(WHO)}
              onRemove={onRemove && (() => setRemoving('ask'))}
            />
          )}
        </motion.div>
      </AnimatePresence>
      </Panel>

      <AnimatePresence>
        {removing && (
          <Sheet title="Remove this person?" onClose={() => setRemoving(null)}>
            <p className="text-pretty wrap-anywhere">This deletes {saved.parent_name ? `${saved.parent_name}'s` : 'their'} calls and schedule. It cannot be undone.</p>
            {removeError && <Banner>{removeError}</Banner>}
            <Button variant="danger" className="w-full ring-1 ring-inset ring-problem" disabled={removing === 'busy'} onClick={remove}>
              {removing === 'busy' ? 'Removing…' : 'Remove'}
            </Button>
          </Sheet>
        )}
      </AnimatePresence>
    </main>
  )
}
