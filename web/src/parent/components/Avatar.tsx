import { HeartPulse } from 'lucide-react'

/** The caller's picture. */
export default function Avatar({ className }: { className: string }) {
  return (
    <div
      aria-hidden
      className={`relative grid shrink-0 place-items-center rounded-full bg-linear-to-b from-brand to-brand-strong ring-1 ring-white/20 ${className}`}
    >
      <HeartPulse className="size-1/2" />
    </div>
  )
}
