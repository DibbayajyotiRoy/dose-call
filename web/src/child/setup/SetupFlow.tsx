import { ArrowLeft, X } from 'lucide-react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'

import type { Language, Medicine, Setup } from '../../api'
import { devView } from '../devView'
import ContactStep from './ContactStep'
import { blankMedicine, cleanMedicine, toDraft } from './draft'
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

const DEV_STEPS: Record<string, number> = { first: 0, schedule: 1, contact: 2 }

/** Three short steps: prescription, schedule, who to call. */
export default function SetupFlow({ saved, languages, phoneCalls, onSaved, onCancel }: Props) {
  const [step, setStep] = useState(() => DEV_STEPS[devView ?? ''] ?? (saved.medicines.length > 0 ? 1 : 0))
  const [medicines, setMedicines] = useState(() => (devView === 'first' ? [] : saved.medicines.map(toDraft)))
  const [contact, setContact] = useState({ child_name: saved.child_name, parent_name: saved.parent_name, phone: saved.phone, lang: saved.lang || languages[0]?.code || 'hi-IN' })
  const reduced = useReducedMotion()

  function go(next: number) {
    setStep(next)
    window.scrollTo(0, 0)
  }

  function review(found: Medicine[]) {
    setMedicines(found.map(toDraft))
    go(1)
  }

  function byHand() {
    if (medicines.length === 0) setMedicines([blankMedicine()])
    go(1)
  }

  return (
    <main className="space-y-5">
      <div className="flex items-center gap-2">
        <div className="size-12 shrink-0">
          {step > 0 && (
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
          {step === 0 && <PrescriptionStep onRead={review} onByHand={byHand} />}
          {step === 1 && <ScheduleStep medicines={medicines} parent={contact.parent_name || 'your parent'} onChange={setMedicines} onDone={() => go(2)} onRescan={() => go(0)} />}
          {step === 2 && <ContactStep contact={contact} languages={languages} medicines={medicines.map(cleanMedicine)} phoneCalls={phoneCalls} onChange={setContact} onSaved={onSaved} />}
        </motion.div>
      </AnimatePresence>
    </main>
  )
}
