export default function StepHeading({ title, text, wideText }: { title: string; text: string; wideText?: boolean }) {
  return (
    <div>
      <h1 className="text-[1.375rem] font-semibold leading-tight sm:text-2xl lg:text-[1.75rem] text-balance">{title}</h1>
      {/* wideText: the step is too full on a phone to also explain itself */}
      <p className={`mt-1 text-[0.875rem] leading-snug text-muted text-pretty ${wideText ? 'max-sm:hidden' : ''}`}>{text}</p>
    </div>
  )
}
