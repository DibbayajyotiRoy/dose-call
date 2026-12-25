const STEPS = ['Prescription', 'Schedule', 'Who to call']

export default function Progress({ step }: { step: number }) {
  return (
    <ol className="flex flex-1 gap-2" aria-label={`Step ${step + 1} of ${STEPS.length}`}>
      {STEPS.map((label, index) => (
        <li key={label} aria-current={index === step ? 'step' : undefined} className="flex-1 text-center">
          <span className={`block h-1.5 rounded-full transition-[background-color] duration-300 ${index <= step ? 'bg-brand' : 'bg-line'}`} />
          <span className={`mt-1.5 block text-xs font-semibold ${index === step ? 'text-ink' : 'text-muted'}`}>{label}</span>
        </li>
      ))}
    </ol>
  )
}
