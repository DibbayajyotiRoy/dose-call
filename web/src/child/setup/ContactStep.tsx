import { Check } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { api, type Language, type Medicine, type Setup, type SetupInput } from '../../api'
import Banner from '../../ui/Banner'
import Button from '../../ui/Button'
import Card from '../../ui/Card'
import Field from '../../ui/Field'
import { contactErrors } from './draft'
import StepHeading from './StepHeading'

type Contact = Pick<SetupInput, 'child_name' | 'parent_name' | 'lang' | 'phone'>

interface Props {
  contact: Contact
  languages: Language[]
  medicines: Medicine[]
  phoneCalls: boolean | null // from /api/health; null until it has loaded
  onChange: (contact: Contact) => void
  onSaved: (setup: Setup) => void
}

export default function ContactStep({ contact, languages, medicines, phoneCalls, onChange, onSaved }: Props) {
  const [checked, setChecked] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const errors = checked ? contactErrors(contact.child_name, contact.parent_name, contact.phone, phoneCalls) : {}
  const name = contact.parent_name.trim()
  const phoneHint =
    phoneCalls === null
      ? undefined
      : phoneCalls
        ? 'Calls go to this phone number. Include the country code, e.g. +91 98765 43210.'
        : "Phone calling isn't set up on this server yet, so calls ring the Dose Call page on their phone instead."

  async function save(event: FormEvent) {
    event.preventDefault()
    setChecked(true)
    if (Object.keys(contactErrors(contact.child_name, contact.parent_name, contact.phone, phoneCalls)).length > 0) return
    setSaving(true)
    setError('')
    try {
      onSaved(await api.saveSetup({ ...contact, child_name: contact.child_name.trim(), parent_name: name, phone: contact.phone.trim(), medicines }))
    } catch (failure) {
      setError((failure as Error).message)
      setSaving(false)
    }
  }

  return (
    <form onSubmit={save} noValidate className="space-y-5">
      <StepHeading title="Who should we call?" text="We'll speak to them in their own language and say we're an AI calling for you." />
      <Card className="space-y-5">
        <Field
          label="Your name"
          hint="The caller says this name out loud, so it should be how it's said. Writing it in your parent's language script (e.g. দিব্যজ্যোতি) helps it sound right."
          error={errors.child_name}
        >
          {(control) => <input {...control} value={contact.child_name} maxLength={40} autoComplete="off" onChange={(e) => onChange({ ...contact, child_name: e.target.value })} />}
        </Field>
        <Field label="What do you call them?" hint="For example Ma, Papa or Dadi." error={errors.parent_name}>
          {(control) => <input {...control} value={contact.parent_name} maxLength={40} autoComplete="off" onChange={(e) => onChange({ ...contact, parent_name: e.target.value })} />}
        </Field>
        <Field label="Language they speak">
          {(control) => (
            <select {...control} value={contact.lang} onChange={(e) => onChange({ ...contact, lang: e.target.value })}>
              {languages.map((language) => (
                <option key={language.code} value={language.code}>
                  {language.label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Their phone number (optional)" hint={phoneHint} error={errors.phone}>
          {(control) => <input {...control} type="tel" inputMode="tel" value={contact.phone} maxLength={20} placeholder="+91 98765 43210" onChange={(e) => onChange({ ...contact, phone: e.target.value })} />}
        </Field>
      </Card>
      {error && <Banner>{error}</Banner>}
      <Button type="submit" className="w-full" disabled={saving}>
        <Check size={20} aria-hidden />
        {saving ? 'Saving…' : name ? `Save and start calling ${name}` : 'Save'}
      </Button>
    </form>
  )
}
