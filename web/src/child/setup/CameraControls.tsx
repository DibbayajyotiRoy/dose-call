import { Check, RotateCcw, X } from 'lucide-react'

import Button from '../../ui/Button'

interface Props {
  taken: boolean
  ready: boolean
  onShoot: () => void
  onClose: () => void
  onRetake: () => void
  onUse: () => void
}

export default function CameraControls({ taken, ready, onShoot, onClose, onRetake, onUse }: Props) {
  return (
    <div className="px-5 pb-[calc(1.5rem+env(safe-area-inset-bottom))] pt-4">
      {taken ? (
        <div className="grid grid-cols-2 gap-3">
          <Button variant="secondary" onClick={onRetake}>
            <RotateCcw size={18} aria-hidden />
            Retake
          </Button>
          <Button onClick={onUse}>
            <Check size={20} aria-hidden />
            Use photo
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-3 items-center">
          <button type="button" onClick={onClose} aria-label="Close camera" className="grid size-14 cursor-pointer place-items-center rounded-full bg-white/10">
            <X size={24} aria-hidden />
          </button>
          <button
            type="button"
            onClick={onShoot}
            disabled={!ready}
            aria-label="Take the photo"
            className="size-20 cursor-pointer justify-self-center rounded-full border-4 border-white p-1 transition-transform active:scale-95 disabled:opacity-40"
          >
            <span className="block size-full rounded-full bg-white" />
          </button>
        </div>
      )}
    </div>
  )
}
