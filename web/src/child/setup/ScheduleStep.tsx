import { Camera, Plus, Trash2 } from 'lucide-react'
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
    <div className="flex min-h-0 flex-col">
      <div className="min-h-0 space-y-3 overflow-y-auto px-4 py-3 sm:px-6 sm:py-5">
      <StepHeading title="Check the medicines" text="Fix anything that doesn’t match the prescription." />
      <div className="flex items-center gap-3 rounded-[10px] bg-foil pl-3">
        <p className="min-w-0 flex-1 py-2 text-[0.875rem] leading-snug wrap-anywhere">
          Calling {parent} {phone ? <span className="whitespace-nowrap">on {phone}</span> : null}
        </p>
        <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem] hover:bg-line!" aria-label="Edit who to call" onClick={onEditContact}>
          Edit
        </Button>
      </div>
      <div className="divide-y divide-line">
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
      </div>

      <div className="mt-0! border-t border-line pt-1">
      <div className="-mx-3 flex flex-wrap justify-between">
        <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem]" disabled={medicines.length >= MAX_MEDICINES} onClick={() => onChange([...medicines, blankMedicine()])}>
          <Plus size={16} aria-hidden />
          Add medicine
        </Button>
        <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem]" onClick={onRescan}>
          <Camera size={16} aria-hidden />
          New photo
        </Button>
      </div>
      </div>

      {checked && medicines.length === 0 && <Banner>Add at least one medicine to continue.</Banner>}
      {checked && invalid > 0 && <Banner>Please fix the {invalid === 1 ? 'medicine' : `${invalid} medicines`} marked in red.</Banner>}

      {error && <Banner>{error}</Banner>}

      {onRemove && (
        <Button variant="danger" className="-mx-3 mt-0! min-h-11! max-w-full px-3! text-[0.875rem]" onClick={onRemove}>
          <Trash2 size={16} aria-hidden />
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
