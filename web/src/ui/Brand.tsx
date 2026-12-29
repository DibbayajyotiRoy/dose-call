import Capsule from './Capsule'
import Logo from './Logo'

/** The name of the app. `alive`: the logo turns in 3D, over the flat one, which shows wherever 3D cannot. */
export default function Brand({ alive }: { alive?: boolean }) {
  return (
    <a href="/" className="stay-brand flex min-h-11 shrink-0 items-center gap-2">
      <span className="group relative grid size-7 place-items-center">
        <Logo className="size-7 transition-opacity group-has-[canvas]:opacity-0" />
        {alive && <Capsule mood="resting" className="absolute -inset-1.5" />}
      </span>
      <span className="text-lg font-semibold tracking-tight">Dose Call</span>
    </a>
  )
}
