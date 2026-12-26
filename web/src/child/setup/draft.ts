import type { Medicine } from '../../api'

/** A medicine being edited; `key` keeps React rows stable while adding and removing. */
export interface DraftMedicine extends Medicine {
  key: number
}

export interface MedicineErrors {
  name?: string
  times?: string
}

export interface ContactErrors {
  child_name?: string
  parent_name?: string
  phone?: string
}

export const MAX_MEDICINES = 20
export const MAX_TIMES = 6

let nextKey = 0

export const toDraft = (medicine: Medicine): DraftMedicine => ({ ...medicine, key: (nextKey += 1) })

export const blankMedicine = () => toDraft({ name: '', dose: '', purpose: '', times: ['08:00'], notes: '' })

export function medicineErrors(medicine: Medicine): MedicineErrors {
  const errors: MedicineErrors = {}
  if (!medicine.name.trim()) errors.name = "Type the medicine's name, or remove this medicine."
  if (medicine.times.some((time) => !time)) errors.times = 'Pick a time, or remove the empty one.'
  return errors
}

export function contactErrors(childName: string, parentName: string, phone: string, phoneCalls: boolean | null): ContactErrors {
  const errors: ContactErrors = {}
  if (!childName.trim()) errors.child_name = 'Tell us your name, so the call can say who it is from.'
  if (!parentName.trim()) errors.parent_name = 'Tell us what to call them, for example Ma or Papa.'
  if (!/^[0-9+\- ]*$/.test(phone)) errors.phone = 'Use only numbers, spaces, + and -.'
  else if (phoneCalls && phone.trim() && !phone.trim().startsWith('+')) errors.phone = 'Add the country code, e.g. +91'
  return errors
}

export function cleanMedicine({ name, dose, purpose, times, notes }: DraftMedicine): Medicine {
  return { name: name.trim(), dose: dose.trim(), purpose: purpose.trim(), times: [...new Set(times)].sort(), notes: notes.trim() }
}
