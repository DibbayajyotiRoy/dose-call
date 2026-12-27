const STEPS = ['Who', 'Prescription', 'Check']

export default function Progress({ step }: { step: number }) {
  return (
    <ol className="flex flex-1 gap-1" aria-label={`Step ${step + 1} of ${STEPS.length}`}>
      {STEPS.map((label, index) => (
        <li key={label} aria-current={index === step ? 'step' : undefined} className="min-w-0 flex-1">
          <span className={`block h-1 ${index <= step ? 'bg-ink' : 'bg-foil'}`} />
          <span className={`block text-[0.875rem] break-words ${index === step ? 'font-bold' : 'text-muted'}`}>{label}</span>
        </li>
      ))}
    </ol>
  )
}
