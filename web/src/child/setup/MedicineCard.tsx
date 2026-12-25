import { Trash2 } from 'lucide-react'

import Card from '../../ui/Card'
import Field from '../../ui/Field'
import type { DraftMedicine, MedicineErrors } from './draft'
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
  return (
    <Card className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="min-w-0 truncate text-lg font-bold">{medicine.name || 'New medicine'}</h2>
        <button
          type="button"
          onClick={onRemove}
          aria-label={`Remove ${medicine.name || 'this medicine'}`}
          className="-my-2 -mr-2 grid size-12 shrink-0 cursor-pointer place-items-center rounded-full text-muted hover:bg-problem-soft hover:text-problem"
        >
          <Trash2 size={20} aria-hidden />
        </button>
      </div>
      <div className="grid grid-cols-[1fr_7rem] gap-3">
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
    </Card>
  )
}
