import { Camera, Check, Phone, Plus } from 'lucide-react'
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
}

export default function ScheduleStep({ medicines, parent, phone, saveLabel, saving, error, onChange, onDone, onRescan, onEditContact }: Props) {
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
      <StepHeading title="Check the medicines" text="Compare with the prescription and fix anything that looks wrong." />
      <div className="flex items-center gap-3 rounded-2xl bg-brand-soft py-1.5 pl-4 pr-1.5 text-brand-strong">
        <Phone size={18} className="shrink-0" aria-hidden />
        <p className="min-w-0 flex-1 text-sm font-semibold break-words">
          Calling {parent} {phone ? <span className="whitespace-nowrap">on {phone}</span> : "on the parent's phone page"}
        </p>
        <Button variant="quiet" className="px-3" aria-label="Edit who to call" onClick={onEditContact}>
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
        <Button variant="soft" className="px-2 whitespace-nowrap" disabled={medicines.length >= MAX_MEDICINES} onClick={() => onChange([...medicines, blankMedicine()])}>
          <Plus size={18} aria-hidden />
          Add medicine
        </Button>
        <Button variant="secondary" className="px-2 whitespace-nowrap" onClick={onRescan}>
          <Camera size={18} aria-hidden />
          New photo
        </Button>
      </div>

      {checked && medicines.length === 0 && <Banner>Add at least one medicine to continue.</Banner>}
      {checked && invalid > 0 && <Banner>Please fix the {invalid === 1 ? 'medicine' : `${invalid} medicines`} marked in red.</Banner>}

      {error && <Banner>{error}</Banner>}

      <BottomBar>
        <Button className="w-full" disabled={saving} onClick={next}>
          <Check size={20} aria-hidden />
          {saving ? 'Saving…' : saveLabel}
        </Button>
      </BottomBar>
    </div>
  )
}
