import { useRef, type ChangeEvent } from 'react'

import Banner from '../../ui/Banner'
import Button from '../../ui/Button'

interface Props {
  error: string
  onFile: (file: File, name: string) => void
  onCamera: () => void
  onSample: () => void
  onByHand: () => void
}

/** Camera or upload, a sample for those without a prescription at hand, or typing. */
export default function PhotoChoices({ error, onFile, onCamera, onSample, onByHand }: Props) {
  const upload = useRef<HTMLInputElement>(null)
  const phoneCamera = useRef<HTMLInputElement>(null)

  function picked(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (file) onFile(file, file.name)
  }

  function takePhoto() {
    // Without a live camera (old browser, or plain http) the phone's own camera app still works.
    if ('mediaDevices' in navigator) onCamera()
    else phoneCamera.current?.click()
  }

  return (
    <div className="space-y-4">
      {error && <Banner>{error}</Banner>}
      <div className="grid gap-3">
        <Button className="min-h-16 text-xl" onClick={takePhoto}>
          Take a photo
        </Button>
        <Button variant="secondary" className="min-h-14" onClick={() => upload.current?.click()}>
          Upload a photo or PDF
        </Button>
      </div>
      <input ref={upload} type="file" accept="image/*,application/pdf" onChange={picked} hidden />
      <input ref={phoneCamera} type="file" accept="image/*" capture="environment" onChange={picked} hidden />
      <div className="flex flex-col items-start border-t border-line pt-1">
        <Button variant="quiet" className="px-0" onClick={onSample}>
          Try a sample prescription
        </Button>
        <Button variant="quiet" className="px-0" onClick={onByHand}>
          Enter medicines by hand
        </Button>
      </div>
    </div>
  )
}
