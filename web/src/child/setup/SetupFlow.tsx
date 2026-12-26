import { ArrowLeft, X } from 'lucide-react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'

import { api, type Language, type Medicine, type Setup } from '../../api'
import { devView } from '../devView'
import ContactStep from './ContactStep'
import { blankMedicine, cleanMedicine, contactErrors, toDraft } from './draft'
import PrescriptionStep from './PrescriptionStep'
import Progress from './Progress'
import ScheduleStep from './ScheduleStep'

interface Props {
  saved: Setup
  languages: Language[]
  phoneCalls: boolean | null
  onSaved: (setup: Setup) => void
  onCancel?: () => void // absent on first run: there is nowhere to go back to
}

const WHO = 0
const PRESCRIPTION = 1
const CHECK = 2

const DEV_STEPS: Record<string, number> = { first: WHO, contact: WHO, schedule: CHECK }

/** Three short steps: who to call, the prescription, a check. All of it is saved at the end. */
export default function SetupFlow({ saved, languages, phoneCalls, onSaved, onCancel }: Props) {
  const [step, setStep] = useState(() => DEV_STEPS[devView ?? ''] ?? (saved.medicines.length > 0 ? CHECK : WHO))
  const [medicines, setMedicines] = useState(() => (devView === 'first' ? [] : saved.medicines.map(toDraft)))
  const [contact, setContact] = useState({ child_name: saved.child_name, parent_name: saved.parent_name, phone: saved.phone, consent: saved.phone !== '', lang: saved.lang || languages[0]?.code || 'hi-IN' })
  const [checkContact, setCheckContact] = useState(false) // show what is wrong with the contact
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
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
    const wrong = contactErrors(contact.child_name, contact.parent_name, contact.phone, contact.consent, phoneCalls)
    if (Object.keys(wrong).length > 0) {
      setCheckContact(true)
      return go(WHO)
    }
    setSaving(true)
    setError('')
    const phone = contact.phone.trim()
    try {
      onSaved(await api.saveSetup({ ...contact, child_name: contact.child_name.trim(), parent_name: name, phone, consent: contact.consent && phone !== '', medicines: medicines.map(cleanMedicine) }))
    } catch (failure) {
      setError((failure as Error).message)
      setSaving(false)
    }
  }

  return (
    <main className="space-y-5">
      <div className="flex items-center gap-2">
        <div className="size-12 shrink-0">
          {step > WHO && (
            <button type="button" onClick={() => go(step - 1)} aria-label="Back" className="grid size-12 cursor-pointer place-items-center rounded-full hover:bg-line/60">
              <ArrowLeft size={22} aria-hidden />
            </button>
          )}
        </div>
        <Progress step={step} />
        <div className="size-12 shrink-0">
          {onCancel && (
            <button type="button" onClick={onCancel} aria-label="Close without saving" className="grid size-12 cursor-pointer place-items-center rounded-full hover:bg-line/60">
              <X size={22} aria-hidden />
            </button>
          )}
        </div>
      </div>

      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={step}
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
              onChange={setContact}
              // someone editing has medicines already: straight back to the check
              onNext={() => go(medicines.length > 0 ? CHECK : PRESCRIPTION)}
            />
          )}
          {step === PRESCRIPTION && <PrescriptionStep onRead={review} onByHand={byHand} />}
          {step === CHECK && (
            <ScheduleStep
              medicines={medicines}
              parent={name || 'your parent'}
              phone={contact.phone.trim()}
              saveLabel={onCancel ? 'Save changes' : `Save and start calling ${name}`}
              saving={saving}
              error={error}
              onChange={setMedicines}
              onDone={save}
              onRescan={() => go(PRESCRIPTION)}
              onEditContact={() => go(WHO)}
            />
          )}
        </motion.div>
      </AnimatePresence>
    </main>
  )
}
