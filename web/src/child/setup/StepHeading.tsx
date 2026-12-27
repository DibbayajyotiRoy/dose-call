export default function StepHeading({ title, text, wideText }: { title: string; text: string; wideText?: boolean }) {
  return (
    <div>
      <h1 className="text-[1.75rem] font-bold leading-[1.1] text-balance">{title}</h1>
      {/* wideText: the step is too full on a phone to also explain itself */}
      <p className={`mt-1 leading-snug text-pretty ${wideText ? 'max-sm:hidden' : ''}`}>{text}</p>
    </div>
  )
}
