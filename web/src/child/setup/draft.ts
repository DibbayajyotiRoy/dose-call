import { isGuest, type Medicine } from '../../api'

/** A medicine being edited; `key` keeps React rows stable while adding and removing. */
export interface DraftMedicine extends Medicine {
  key: number
}

export interface MedicineErrors {
  name?: string
  times?: string
}

export interface ContactErrors {
  relation?: string
  child_name?: string
  parent_name?: string
  phone?: string
  child_phone?: string
  consent?: string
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

/** An Indian mobile typed without its country code gets it. */
export function withCountryCode(phone: string) {
  const digits = phone.replace(/[ -]/g, '')
  return /^0?[6-9]\d{9}$/.test(digits) ? `+91 ${digits.slice(-10)}` : phone.trim()
}

export function contactErrors(childName: string, parentName: string, phone: string, consent: boolean, phoneCalls: boolean | null, childPhone: string): ContactErrors {
  const errors: ContactErrors = {}
  if (!childName.trim()) errors.child_name = 'Tell us your name, so the call can say who it is from.'
  if (!parentName.trim()) errors.parent_name = 'Tell us what to call them, for example Ma or Papa.'
  if (!/^[0-9+\- ]*$/.test(phone)) errors.phone = 'Use only numbers, spaces, + and -.'
  else if (phoneCalls && !isGuest && !phone.trim()) errors.phone = 'Add their mobile number, so we can call them.'
  else if (phoneCalls && phone.trim() && !/^\+91[6-9]\d{9}$/.test(withCountryCode(phone).replace(/[ -]/g, ''))) errors.phone = 'Enter a 10-digit Indian mobile number.'
  // asked only when there is a number to put through from
  if (phone.trim() && childPhone.trim()) {
    const digits = childPhone.replace(/[ -]/g, '')
    if (!/^[0-9+\- ]*$/.test(childPhone)) errors.child_phone = 'Use only numbers, spaces, + and -.'
    else if (!/^(\+?91|0)?[6-9]\d{9}$/.test(digits)) errors.child_phone = 'Your number must be an Indian mobile, like +91 98765 43210.'
    else if (digits.slice(-10) === phone.replace(/[ -]/g, '').slice(-10)) errors.child_phone = 'Your number must be different from theirs.'
  }
  if (phone.trim() && !consent) errors.consent = phoneCalls ? 'Tick this box first.' : 'Tick this box, or leave the phone number empty.'
  return errors
}

export function cleanMedicine({ name, dose, purpose, times, notes }: DraftMedicine): Medicine {
  return { name: name.trim(), dose: dose.trim(), purpose: purpose.trim(), times: [...new Set(times)].sort(), notes: notes.trim() }
}
