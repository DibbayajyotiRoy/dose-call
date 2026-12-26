import { ArrowRight } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import type { Language, SetupInput } from '../../api'
import Button from '../../ui/Button'
import Card from '../../ui/Card'
import Field from '../../ui/Field'
import BottomBar from './BottomBar'
import { contactErrors } from './draft'
import StepHeading from './StepHeading'

type Contact = Pick<SetupInput, 'child_name' | 'parent_name' | 'lang' | 'phone'> & { consent: boolean }

interface Props {
  contact: Contact
  languages: Language[]
  phoneCalls: boolean | null // from /api/health; null until it has loaded
  checkNow: boolean // sent back here to fix something
  onChange: (contact: Contact) => void
  onNext: () => void
}

export default function ContactStep({ contact, languages, phoneCalls, checkNow, onChange, onNext }: Props) {
  const [checked, setChecked] = useState(checkNow)
  const errors = checked ? contactErrors(contact.child_name, contact.parent_name, contact.phone, contact.consent, phoneCalls) : {}
  const phoneHint =
    phoneCalls === null
      ? undefined
      : phoneCalls
        ? 'An Indian mobile number, e.g. +91 98765 43210.'
        : "Phone calling isn't set up on this server yet, so calls ring the Dose Call page on their phone instead."

  function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setChecked(true)
    const form = event.currentTarget
    if (Object.keys(contactErrors(contact.child_name, contact.parent_name, contact.phone, contact.consent, phoneCalls)).length === 0) onNext()
    // after the errors render, take the reader to the first one
    else requestAnimationFrame(() => form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus())
  }

  return (
    <form onSubmit={next} noValidate className="space-y-4">
      <StepHeading title="Who should we call?" text="We speak to them in their language, and say we're an AI calling for you." />
      <Card className="space-y-4">
        <Field label="Your name" hint="Said aloud on the call. Their script (e.g. দিব্যজ্যোতি) sounds best." error={errors.child_name}>
          {(control) => <input {...control} value={contact.child_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, child_name: e.target.value })} />}
        </Field>
        <Field label="What do you call them?" hint="For example Ma, Papa or Dadi." error={errors.parent_name}>
          {(control) => <input {...control} value={contact.parent_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, parent_name: e.target.value })} />}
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
          {(control) => <input {...control} type="tel" inputMode="tel" autoComplete="off" value={contact.phone} maxLength={20} placeholder="+91 98765 43210" onChange={(e) => onChange({ ...contact, phone: e.target.value, consent: false })} />}
        </Field>
        {contact.phone.trim() && (
          <div>
            <label className="flex min-h-12 cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                className="size-6 shrink-0 accent-brand"
                checked={contact.consent}
                aria-invalid={Boolean(errors.consent)}
                aria-describedby={errors.consent ? 'consent-error' : undefined}
                onChange={(e) => onChange({ ...contact, consent: e.target.checked })}
              />
              <span className="text-pretty">They know an AI assistant will call them, and they agreed.</span>
            </label>
            {errors.consent && (
              <p id="consent-error" className="mt-1.5 text-sm font-medium text-problem">
                {errors.consent}
              </p>
            )}
          </div>
        )}
      </Card>
      <BottomBar>
        <Button type="submit" className="w-full">
          Next
          <ArrowRight size={18} aria-hidden />
        </Button>
      </BottomBar>
    </form>
  )
}
