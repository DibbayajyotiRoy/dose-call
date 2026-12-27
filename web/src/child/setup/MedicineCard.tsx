import { useState } from 'react'

import Button from '../../ui/Button'
import Field from '../../ui/Field'
import { clock } from '../../ui/format'
import { medicineErrors, type DraftMedicine, type MedicineErrors } from './draft'
import TimeList from './TimeList'

interface Props {
  medicine: DraftMedicine
  parent: string
  errors: MedicineErrors
  onChange: (medicine: DraftMedicine) => void
  onRemove: () => void
}

export default function MedicineCard({ medicine, parent, errors, onChange, onRemove }: Props) {
  const set = (part: Partial<DraftMedicine>) => onChange({ ...medicine, ...part })
  const incomplete = Object.keys(medicineErrors(medicine)).length > 0
  const [open, setOpen] = useState(incomplete) // fields show at once when something is missing
  // and stay open while it is being fixed, rather than closing mid-word
  if (!open && Object.keys(errors).length > 0) setOpen(true)
  const label = medicine.name || 'this medicine'

  if (!open) {
    const times = medicine.times.map(clock).join(', ') || "no daily time, so we won't call"
    return (
      <div className="flex items-center gap-3 border-b border-line pb-2">
        <div className="min-w-0 flex-1">
          <h2 className="text-lg font-bold leading-tight break-words">
            {medicine.name} <span className="font-medium text-muted">{medicine.dose}</span>
          </h2>
          <p className="text-[0.9375rem] leading-snug text-muted break-words first-letter:uppercase">{medicine.purpose || 'What it is for: not set'}</p>
          <p className="text-[0.9375rem] font-semibold tabular-nums">{times}</p>
        </div>
        <Button variant="secondary" className="px-3.5" aria-label={`Edit ${label}`} onClick={() => setOpen(true)}>
          Edit
        </Button>
      </div>
    )
  }

  return (
    <div className="space-y-3 border-b-2 border-ink pb-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="min-w-0 truncate text-xl font-bold">{medicine.name || 'New medicine'}</h2>
        <Button variant="danger" className="-mr-3 px-3" onClick={onRemove} aria-label={`Remove ${label}`}>
          Remove
        </Button>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_7rem]">
        <Field label="Name" error={errors.name}>
          {(control) => <input {...control} value={medicine.name} maxLength={60} autoComplete="off" onChange={(e) => set({ name: e.target.value })} />}
        </Field>
        <Field label="Dose">
          {(control) => <input {...control} value={medicine.dose} maxLength={40} autoComplete="off" placeholder="5 mg" onChange={(e) => set({ dose: e.target.value })} />}
        </Field>
      </div>
      <Field label="What is it for?" hint={`This is what ${parent} will hear, e.g. “blood pressure”.`}>
        {(control) => <input {...control} value={medicine.purpose} maxLength={40} autoComplete="off" placeholder="blood pressure" onChange={(e) => set({ purpose: e.target.value })} />}
      </Field>
      <TimeList name={medicine.name} times={medicine.times} error={errors.times} onChange={(times) => set({ times })} />
      <Field label="Notes">
        {(control) => <input {...control} value={medicine.notes} maxLength={200} autoComplete="off" placeholder="after food" onChange={(e) => set({ notes: e.target.value })} />}
      </Field>
      <Button variant="secondary" className="w-full" disabled={incomplete} onClick={() => setOpen(false)}>
        Done
      </Button>
    </div>
  )
}
