import { useState, type FormEvent } from 'react'

import { isGuest, RELATIONS, type Language, type Relation, type SetupInput } from '../../api'
import Avatar from '../../ui/Avatar'
import Button from '../../ui/Button'
import Field from '../../ui/Field'
import BottomBar from './BottomBar'
import { contactErrors, type ContactErrors } from './draft'
import StepHeading from './StepHeading'

type Contact = Pick<SetupInput, 'child_name' | 'parent_name' | 'lang' | 'phone'> & { relation: Relation | undefined; child_phone: string; consent: boolean }

interface Props {
  contact: Contact
  languages: Language[]
  phoneCalls: boolean | null // from /api/health; null until it has loaded
  checkNow: boolean // sent back here to fix something
  adding?: boolean // then who they are has to be picked
  refused: string // why the server would not take the child's number
  onChange: (contact: Contact) => void
  onNext: () => void
}

// what people are usually called; other relations go by their own name
const CALLED: Partial<Record<Relation, string>> = { mother: 'Ma', father: 'Baba', grandmother: 'Dadi', grandfather: 'Dada' }

export default function ContactStep({ contact, languages, phoneCalls, checkNow, adding, refused, onChange, onNext }: Props) {
  const [checked, setChecked] = useState(checkNow)
  const wrong = () => ({
    ...(adding && !contact.relation && { relation: 'Pick who they are.' }),
    ...contactErrors(contact.child_name, contact.parent_name, contact.phone, contact.consent, phoneCalls, contact.child_phone),
  })
  const errors: ContactErrors = checked ? wrong() : {}
  const minor = contact.relation === 'daughter' || contact.relation === 'son'

  function pick(relation: Relation) {
    const typed = contact.parent_name.trim()
    // a name typed by hand stays; a suggested one follows the relation
    const suggested = !typed || typed === CALLED[contact.relation ?? 'other']
    onChange({ ...contact, relation, parent_name: suggested ? (CALLED[relation] ?? '') : contact.parent_name })
  }
  const phoneHint =
    phoneCalls !== false
      ? undefined // the placeholder shows the shape
      : "Phone calling isn't set up on this server yet, so calls ring the Dose Call page on their phone instead."

  function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setChecked(true)
    const form = event.currentTarget
    if (Object.keys(wrong()).length === 0) onNext()
    // after the errors render, take the reader to the first one
    else requestAnimationFrame(() => form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus())
  }

  return (
    <form onSubmit={next} noValidate className="flex min-h-0 flex-1 flex-col gap-2">
      <div className="-mx-1 min-h-0 flex-1 space-y-3 overflow-y-auto px-1">
      <StepHeading title="Who do we call?" text="We speak their language, and say we're an AI calling for you." wideText />
      <fieldset aria-describedby={errors.relation ? 'relation-error' : undefined}>
        <legend className="sr-only">They are your</legend>
        <div className="grid grid-cols-4 gap-1 sm:grid-cols-6">
          {RELATIONS.map((relation, i) => (
            <label key={relation} className="flex min-w-0 cursor-pointer flex-col items-center rounded-[10px] py-1 text-[0.875rem] leading-tight ring-inset has-checked:bg-foil has-checked:font-bold has-checked:ring-2 has-checked:ring-ink has-focus-visible:outline-3 has-focus-visible:outline-ink">
              <input type="radio" name="relation" className="sr-only" checked={contact.relation === relation} aria-invalid={Boolean(errors.relation) && i === 0} onChange={() => pick(relation)} />
              <Avatar relation={relation} size={40} />
              <span className="first-letter:uppercase">{relation}</span>
            </label>
          ))}
        </div>
        {errors.relation && (
          <p id="relation-error" className="mt-1 font-medium text-problem">
            {errors.relation}
          </p>
        )}
      </fieldset>
      <div className="grid grid-cols-1 items-start gap-2.5 sm:grid-cols-2">
        <Field label="You call them" error={errors.parent_name}>
          {(control) => <input {...control} placeholder="Ma, Baba, their name" value={contact.parent_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, parent_name: e.target.value })} />}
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
        {isGuest ? (
          <p className="leading-snug text-muted">Sign up to call a real phone.</p>
        ) : (
          <Field label={phoneCalls === false ? 'Their phone number (optional)' : 'Their phone number'} hint={phoneHint} error={errors.phone}>
            {(control) => <input {...control} type="tel" inputMode="tel" autoComplete="off" value={contact.phone} maxLength={20} placeholder="+91 98765 43210" onChange={(e) => onChange({ ...contact, phone: e.target.value, consent: false })} />}
          </Field>
        )}
        </div>
        <div className="sm:col-span-2">
        <Field label="Your name" error={errors.child_name}>
          {(control) => <input {...control} placeholder="Best in their script" value={contact.child_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, child_name: e.target.value })} />}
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
              <span className="text-pretty">{minor ? 'They agreed to be called, or I am their guardian.' : 'They know an AI assistant will call them, and they agreed.'}</span>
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
