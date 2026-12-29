import Logo from './Logo'

export default function Brand() {
  return (
    <a href="/" className="stay-brand flex min-h-11 shrink-0 items-center gap-2">
      <Logo className="size-7" />
      <span className="text-lg font-semibold tracking-tight">Dose Call</span>
    </a>
  )
}
