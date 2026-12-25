import { Info, Plus, X } from 'lucide-react'

import { CONTROL_CLASS } from '../../ui/Field'
import { MAX_TIMES } from './draft'

interface Props {
  name: string
  times: string[]
  error?: string
  onChange: (times: string[]) => void
}

export default function TimeList({ name, times, error, onChange }: Props) {
  return (
    <fieldset>
      <legend className="mb-1.5 text-sm font-semibold">When to call</legend>
      {times.length === 0 && (
        <p className="mb-2 flex gap-2 rounded-xl bg-notyet-soft px-3 py-2.5 text-sm text-notyet">
          <Info size={18} className="shrink-0" aria-hidden />
          Not on a daily schedule — we won't call about it.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {times.map((time, index) => (
          <div key={index} className="flex items-center rounded-xl bg-surface ring-1 ring-inset ring-line">
            <input
              type="time"
              value={time}
              aria-label={`Time ${index + 1}${name ? ` for ${name}` : ''}`}
              aria-invalid={Boolean(error) && !time}
              onChange={(e) => onChange(times.map((t, i) => (i === index ? e.target.value : t)))}
              className={`${CONTROL_CLASS} w-[8.5rem]! bg-transparent! pr-1! tabular-nums ring-0! aria-invalid:ring-2!`}
            />
            <button
              type="button"
              aria-label={`Remove time ${index + 1}`}
              onClick={() => onChange(times.filter((_, i) => i !== index))}
              className="grid size-12 cursor-pointer place-items-center rounded-xl text-muted hover:text-problem"
            >
              <X size={18} aria-hidden />
            </button>
          </div>
        ))}
        {times.length < MAX_TIMES && (
          <button
            type="button"
            onClick={() => onChange([...times, ''])}
            className="flex min-h-12 cursor-pointer items-center gap-1.5 rounded-xl px-3.5 text-sm font-semibold text-brand-strong hover:bg-brand-soft"
          >
            <Plus size={16} aria-hidden />
            Add time
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="mt-1.5 text-sm font-medium text-problem">
          {error}
        </p>
      )}
    </fieldset>
  )
}
