import { CameraOff } from 'lucide-react'

import Button from '../../ui/Button'

/** Shown when the live camera is denied or missing: the phone's camera app still works. */
export default function CameraFallback({ onPhoto, onClose }: { onPhoto: (photo: Blob) => void; onClose: () => void }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 px-6 text-center">
      <CameraOff size={44} aria-hidden />
      <h2 className="text-xl font-semibold">We can't open the camera here</h2>
      <p className="text-white/75 text-pretty">It may be blocked in your browser. You can still take the picture with your phone's camera.</p>
      <label className="flex min-h-12 w-full cursor-pointer items-center justify-center rounded-[10px] bg-white px-5 py-3 font-medium text-ink focus-within:outline-3 focus-within:outline-offset-2 focus-within:outline-white">
        Open phone camera
        <input
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) onPhoto(file)
          }}
        />
      </label>
      <Button variant="quiet" className="w-full text-white! hover:bg-white/10!" onClick={onClose}>
        Go back
      </Button>
    </div>
  )
}
