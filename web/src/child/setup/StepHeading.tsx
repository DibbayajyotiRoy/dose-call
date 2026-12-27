export default function StepHeading({ title, text }: { title: string; text: string }) {
  return (
    <div>
      <h1 className="text-[1.75rem] font-bold leading-[1.1] text-balance">{title}</h1>
      <p className="mt-1 leading-snug text-pretty">{text}</p>
    </div>
  )
}
