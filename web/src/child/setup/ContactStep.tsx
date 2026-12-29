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
    <form onSubmit={next} noValidate className="flex min-h-0 flex-col">
      <div className="min-h-0 space-y-1.5 overflow-y-auto px-4 pt-2.5 pb-0.5 sm:space-y-2 sm:px-6 sm:py-3">
      <StepHeading title="Who do we call?" text="We speak their language, and say we're an AI calling for you." wideText />
      <fieldset className="max-sm:-mt-1" aria-describedby={errors.relation ? 'relation-error' : undefined}>
        <legend className="sr-only">They are your</legend>
        <div className="-mx-2 grid grid-cols-[repeat(4,auto)] justify-between gap-y-1 sm:mx-0 sm:grid-cols-[repeat(6,auto)]">
          {RELATIONS.map((relation, i) => (
            <label key={relation} className="flex min-h-11 min-w-0 cursor-pointer flex-col items-center gap-0.5 rounded-[10px] py-1 text-[0.875rem] leading-tight tracking-tight sm:px-2 text-muted hover:bg-foil/60 has-checked:bg-foil has-checked:font-medium has-checked:text-ink has-focus-visible:outline-2 has-focus-visible:outline-ink">
              <input type="radio" name="relation" className="sr-only" checked={contact.relation === relation} aria-invalid={Boolean(errors.relation) && i === 0} onChange={() => pick(relation)} />
              <Avatar relation={relation} size={36} />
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
      <div className="grid grid-cols-2 items-start gap-x-3 gap-y-1.5 *:min-w-0 sm:gap-y-2 [&_input:not([type=checkbox])]:min-h-11 [&_label]:mb-1 [&_p]:mt-0.5 [&_p]:text-[0.875rem] [&_select]:min-h-11">
        <Field label="You call them" error={errors.parent_name}>
          {(control) => <input {...control} placeholder="Ma, Baba…" value={contact.parent_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, parent_name: e.target.value })} />}
        </Field>
        <div>
        <Field label="Language">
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
        <div>
        {isGuest ? (
          <p className="text-[0.875rem] leading-snug text-muted sm:pt-9">Sign up to call a real phone.</p>
        ) : (
          <Field label={phoneCalls === false ? 'Their phone number (optional)' : 'Their phone number'} hint={phoneHint} error={errors.phone}>
            {(control) => <input {...control} type="tel" inputMode="tel" autoComplete="off" value={contact.phone} maxLength={20} placeholder="+91 98765 43210" onChange={(e) => onChange({ ...contact, phone: e.target.value, consent: false })} />}
          </Field>
        )}
        </div>
        <div>
        <Field label="Your name" error={errors.child_name}>
          {(control) => <input {...control} placeholder="Best in their script" value={contact.child_name} maxLength={40} autoComplete="off" autoCapitalize="words" onChange={(e) => onChange({ ...contact, child_name: e.target.value })} />}
        </Field>
        </div>
        {contact.phone.trim() && (
          <div className="col-span-2">
            <Field label="Your phone number (optional)" hint="In an emergency, we connect them to you." error={errors.child_phone || refused}>
              {(control) => <input {...control} type="tel" inputMode="tel" autoComplete="tel" value={contact.child_phone} maxLength={20} placeholder="+91 98765 43210" onChange={(e) => onChange({ ...contact, child_phone: e.target.value })} />}
            </Field>
          </div>
        )}
        {contact.phone.trim() && (
          <div className="col-span-2 -mt-1">
            <label className="flex min-h-11 cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                className="size-5 shrink-0 accent-ink"
                checked={contact.consent}
                aria-invalid={Boolean(errors.consent)}
                aria-describedby={errors.consent ? 'consent-error' : undefined}
                onChange={(e) => onChange({ ...contact, consent: e.target.checked })}
              />
              <span className="text-[0.875rem] leading-snug text-pretty">{minor ? 'They agreed to be called, or I am their guardian.' : 'They know an AI assistant will call them, and they agreed.'}</span>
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
