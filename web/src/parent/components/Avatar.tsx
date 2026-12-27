import Logo from '../../ui/Logo'

/** The caller's picture. */
export default function Avatar({ className }: { className: string }) {
  return (
    <div
      aria-hidden
      className={`relative grid shrink-0 place-items-center rounded-full bg-white ${className}`}
    >
      <Logo className="size-3/5" />
    </div>
  )
}
