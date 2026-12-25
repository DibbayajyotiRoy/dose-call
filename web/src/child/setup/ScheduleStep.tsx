import { ArrowRight, Camera, Plus } from 'lucide-react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'

import Banner from '../../ui/Banner'
import Button from '../../ui/Button'
import { blankMedicine, MAX_MEDICINES, medicineErrors, type DraftMedicine } from './draft'
import MedicineCard from './MedicineCard'
import StepHeading from './StepHeading'

interface Props {
  medicines: DraftMedicine[]
  parent: string // who will hear the purpose
  onChange: (medicines: DraftMedicine[]) => void
  onDone: () => void
  onRescan: () => void
}

export default function ScheduleStep({ medicines, parent, onChange, onDone, onRescan }: Props) {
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
    <div className="space-y-4">
      <StepHeading title="Check the schedule" text="Compare with the prescription and fix anything that looks wrong." />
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
        <Button variant="soft" className="px-3" disabled={medicines.length >= MAX_MEDICINES} onClick={() => onChange([...medicines, blankMedicine()])}>
          <Plus size={18} aria-hidden />
          Add medicine
        </Button>
        <Button variant="secondary" className="px-3" onClick={onRescan}>
          <Camera size={18} aria-hidden />
          New photo
        </Button>
      </div>

      {checked && medicines.length === 0 && <Banner>Add at least one medicine to continue.</Banner>}
      {checked && invalid > 0 && <Banner>Please fix the {invalid === 1 ? 'medicine' : `${invalid} medicines`} marked in red.</Banner>}

      <div className="sticky bottom-0 -mx-4 bg-gradient-to-t from-canvas from-70% to-transparent px-4 pb-[calc(0.75rem+env(safe-area-inset-bottom))] pt-5">
        <Button className="w-full" onClick={next}>
          Looks right
          <ArrowRight size={18} aria-hidden />
        </Button>
      </div>
    </div>
  )
}
