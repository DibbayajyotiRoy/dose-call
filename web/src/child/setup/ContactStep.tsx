import { useState, type FormEvent } from 'react'

import type { Language, SetupInput } from '../../api'
import Button from '../../ui/Button'
import Field from '../../ui/Field'
import BottomBar from './BottomBar'
import { contactErrors } from './draft'
import StepHeading from './StepHeading'

type Contact = Pick<SetupInput, 'child_name' | 'parent_name' | 'lang' | 'phone'> & { child_phone: string; consent: boolean }

interface Props {
  contact: Contact
  languages: Language[]
  phoneCalls: boolean | null // from /api/health; null until it has loaded
  checkNow: boolean // sent back here to fix something
  refused: string // why the server would not take the child's number
  onChange: (contact: Contact) => void
  onNext: () => void
}

export default function ContactStep({ contact, languages, phoneCalls, checkNow, refused, onChange, onNext }: Props) {
  const [checked, setChecked] = useState(checkNow)
  const errors = checked ? contactErrors(contact.child_name, contact.parent_name, contact.phone, contact.consent, phoneCalls, contact.child_phone) : {}
  const phoneHint =
    phoneCalls === null
      ? undefined
      : phoneCalls
        ? undefined // the placeholder shows the shape
        : "Phone calling isn't set up on this server yet, so calls ring the Dose Call page on their phone instead."

  function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setChecked(true)
    const form = event.currentTarget
    if (Object.keys(contactErrors(contact.child_name, contact.parent_name, contact.phone, contact.consent, phoneCalls, contact.child_phone)).length === 0) onNext()
    // after the errors render, take the reader to the first one
    else requestAnimationFrame(() => form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus())
  }

  return (
    <form onSubmit={next} noValidate className="flex min-h-0 flex-1 flex-col gap-2">
      <div className="-mx-1 min-h-0 flex-1 space-y-3 overflow-y-auto px-1">
      <StepHeading title="Who should we call?" text="We speak their language, and say we're an AI calling for you." wideText />
      <div className="grid grid-cols-1 items-start gap-2.5 sm:grid-cols-2">
        <Field label="Your name" error={errors.child_name}>
          {(control) => <input {...control} placeholder="Best in their script" value={contact.child_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, child_name: e.target.value })} />}
        </Field>
        <Field label="You call them" error={errors.parent_name}>
          {(control) => <input {...control} placeholder="Ma, Papa, Dadi…" value={contact.parent_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, parent_name: e.target.value })} />}
        </Field>
        <div className="sm:col-span-2">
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
        </div>
        <div className="sm:col-span-2">
        <Field label="Their phone number (optional)" hint={phoneHint} error={errors.phone}>
          {(control) => <input {...control} type="tel" inputMode="tel" autoComplete="off" value={contact.phone} maxLength={20} placeholder="+91 98765 43210" onChange={(e) => onChange({ ...contact, phone: e.target.value, consent: false })} />}
        </Field>
        </div>
        {contact.phone.trim() && (
          <div className="sm:col-span-2">
            <Field label="Your phone number (optional)" hint="In an emergency, we connect them to you." error={errors.child_phone || refused}>
              {(control) => <input {...control} type="tel" inputMode="tel" autoComplete="tel" value={contact.child_phone} maxLength={20} placeholder="+91 98765 43210" onChange={(e) => onChange({ ...contact, child_phone: e.target.value })} />}
            </Field>
          </div>
        )}
        {contact.phone.trim() && (
          <div className="sm:col-span-2">
            <label className="flex min-h-12 cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                className="size-6 shrink-0 accent-ink"
                checked={contact.consent}
                aria-invalid={Boolean(errors.consent)}
                aria-describedby={errors.consent ? 'consent-error' : undefined}
                onChange={(e) => onChange({ ...contact, consent: e.target.checked })}
              />
              <span className="text-pretty">They know an AI assistant will call them, and they agreed.</span>
            </label>
            {errors.consent && (
              <p id="consent-error" className="mt-1 font-medium text-problem">
                {errors.consent}
              </p>
            )}
          </div>
        )}
      </div>
      </div>
      <BottomBar>
        <Button type="submit" className="w-full">
          Next
        </Button>
      </BottomBar>
    </form>
  )
}
