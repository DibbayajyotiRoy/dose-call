const STEPS = ['Who', 'Prescription', 'Check']

export default function Progress({ step }: { step: number }) {
  return (
    <ol className="flex flex-1 items-center gap-1.5" aria-label={`Step ${step + 1} of ${STEPS.length}`}>
      {STEPS.map((label, index) => (
        <li key={label} aria-current={index === step ? 'step' : undefined} className="min-w-0 flex-1">
          <span className={`block h-1 rounded-full ${index <= step ? 'bg-ink' : 'bg-line'}`} />
          <span className="sr-only">{label}</span>
        </li>
      ))}
    </ol>
  )
}
