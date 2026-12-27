import Logo from './Logo'

export default function Brand() {
  return (
    <a href="/" className="flex min-h-11 shrink-0 items-center gap-2">
      <Logo className="size-7" />
      <span className="text-xl font-bold">Dose Call</span>
    </a>
  )
}
