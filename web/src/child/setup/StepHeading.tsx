export default function StepHeading({ title, text }: { title: string; text: string }) {
  return (
    <div className="px-1">
      <h1 className="text-2xl font-bold tracking-tight text-balance">{title}</h1>
      <p className="mt-1.5 text-muted text-pretty">{text}</p>
    </div>
  )
}
