const STEPS = ['Who', 'Prescription', 'Check']

export default function Progress({ step }: { step: number }) {
  return (
    <ol className="flex flex-1 items-start gap-1 pt-[21px]" aria-label={`Step ${step + 1} of ${STEPS.length}`}>
      {STEPS.map((label, index) => (
        <li key={label} aria-current={index === step ? 'step' : undefined} className="min-w-0 flex-1">
          <span className={`block h-0.5 rounded-full ${index <= step ? 'bg-ink' : 'bg-line'}`} />
          <span className={index === step ? 'mt-1.5 block text-[0.875rem] font-medium leading-tight break-words' : 'sr-only'}>{label}</span>
        </li>
      ))}
    </ol>
  )
}
