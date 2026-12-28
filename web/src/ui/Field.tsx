import { useId, type ReactNode } from 'react'

export interface ControlProps {
  id: string
  className: string
  'aria-invalid': boolean
  'aria-describedby': string | undefined
}

interface Props {
  label: string
  hint?: string
  error?: string
  children: (control: ControlProps) => ReactNode
}

export const CONTROL_CLASS =
  'min-h-12 w-full min-w-0 rounded-[10px] border-0 bg-white px-3 text-base text-ink ring-1 ring-inset ring-edge/60 hover:ring-edge placeholder:text-muted aria-invalid:ring-2 aria-invalid:ring-problem'

/** Label, control, hint and error, wired together for screen readers. */
export default function Field({ label, hint, error, children }: Props) {
  const id = useId()
  const noteId = `${id}-note`
  const note = error || hint
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-[0.9375rem] font-medium">
        {label}
      </label>
      {children({ id, className: CONTROL_CLASS, 'aria-invalid': Boolean(error), 'aria-describedby': note ? noteId : undefined })}
      {note && (
        <p id={noteId} className={`mt-1 text-[0.9375rem] leading-snug text-pretty ${error ? 'font-medium text-problem' : 'text-muted'}`}>
          {note}
        </p>
      )}
    </div>
  )
}
