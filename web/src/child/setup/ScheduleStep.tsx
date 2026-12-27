import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'

import Banner from '../../ui/Banner'
import Button from '../../ui/Button'
import BottomBar from './BottomBar'
import { blankMedicine, MAX_MEDICINES, medicineErrors, type DraftMedicine } from './draft'
import MedicineCard from './MedicineCard'
import StepHeading from './StepHeading'

interface Props {
  medicines: DraftMedicine[]
  parent: string // who will hear the purpose
  phone: string // "" when calls ring on the parent's page
  saveLabel: string
  saving: boolean
  error: string // why the save failed
  onChange: (medicines: DraftMedicine[]) => void
  onDone: () => void
  onRescan: () => void
  onEditContact: () => void
  onRemove?: () => void // absent for a new person and for the only one
}

export default function ScheduleStep({ medicines, parent, phone, saveLabel, saving, error, onChange, onDone, onRescan, onEditContact, onRemove }: Props) {
  const [checked, setChecked] = useState(false)
  const reduced = useReducedMotion()
  const invalid = medicines.filter((m) => Object.keys(medicineErrors(m)).length > 0).length

  function next() {
    setChecked(true)
    if (medicines.length > 0 && invalid === 0) onDone()
    // after the errors render, take the reader to the first one
    else requestAnimationFrame(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus())
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-2">
      <div className="-mx-1 min-h-0 flex-1 space-y-3 overflow-y-auto px-1">
      <StepHeading title="Check the medicines" text="Compare with the prescription and fix anything that looks wrong." />
      <div className="flex items-center gap-3 border-y border-line">
        <p className="min-w-0 flex-1 py-1 font-semibold leading-snug wrap-anywhere">
          Calling {parent} {phone ? <span className="whitespace-nowrap">on {phone}</span> : "on their phone page"}
        </p>
        <Button variant="quiet" className="min-h-11 px-2" aria-label="Edit who to call" onClick={onEditContact}>
          Edit
        </Button>
      </div>
      <AnimatePresence initial={false}>
        {medicines.map((medicine) => (
          <motion.div
            key={medicine.key}
            layout={reduced ? false : 'position'}
            initial={{ opacity: 0, y: reduced ? 0 : 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, scale: reduced ? 1 : 0.96 }}
          >
            <MedicineCard
              medicine={medicine}
              parent={parent}
              errors={checked ? medicineErrors(medicine) : {}}
              onChange={(changed) => onChange(medicines.map((m) => (m.key === changed.key ? changed : m)))}
              onRemove={() => onChange(medicines.filter((m) => m.key !== medicine.key))}
            />
          </motion.div>
        ))}
      </AnimatePresence>

      <div className="grid grid-cols-2 gap-3">
        <Button variant="secondary" className="min-h-11 px-2" disabled={medicines.length >= MAX_MEDICINES} onClick={() => onChange([...medicines, blankMedicine()])}>
          Add medicine
        </Button>
        <Button variant="secondary" className="min-h-11 px-2" onClick={onRescan}>
          New photo
        </Button>
      </div>

      {checked && medicines.length === 0 && <Banner>Add at least one medicine to continue.</Banner>}
      {checked && invalid > 0 && <Banner>Please fix the {invalid === 1 ? 'medicine' : `${invalid} medicines`} marked in red.</Banner>}

      {error && <Banner>{error}</Banner>}

      {onRemove && (
        <Button variant="danger" className="max-w-full px-2!" onClick={onRemove}>
          <span className="truncate">Remove {parent}</span>
        </Button>
      )}

      </div>

      <BottomBar>
        <Button className="w-full" disabled={saving} onClick={next}>
          {saving ? 'Saving…' : saveLabel}
        </Button>
      </BottomBar>
    </div>
  )
}
