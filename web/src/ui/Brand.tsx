import { HeartPulse } from 'lucide-react'

export default function Brand() {
  return (
    <div className="flex shrink-0 items-center gap-2.5">
      <span className="grid size-10 place-items-center rounded-xl bg-brand text-white">
        <HeartPulse size={22} aria-hidden />
      </span>
      <span className="text-xl font-bold tracking-tight">Dose Call</span>
    </div>
  )
}
