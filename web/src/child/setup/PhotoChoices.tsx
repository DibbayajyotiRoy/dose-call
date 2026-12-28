import { Camera, FileText, PencilLine, Upload } from 'lucide-react'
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
      <div className="grid gap-2">
        <Button onClick={takePhoto}>
          <Camera size={18} aria-hidden />
          Take a photo
        </Button>
        <Button variant="secondary" onClick={() => upload.current?.click()}>
          <Upload size={18} aria-hidden />
          Upload a photo or PDF
        </Button>
      </div>
      <input ref={upload} type="file" accept="image/*,application/pdf" onChange={picked} hidden />
      <input ref={phoneCamera} type="file" accept="image/*" capture="environment" onChange={picked} hidden />
      <div className="-mx-3 flex flex-col items-start border-t border-line pt-2">
        <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem]" onClick={onSample}>
          <FileText size={16} aria-hidden />
          Try a sample prescription
        </Button>
        <Button variant="quiet" className="min-h-11! px-3! text-[0.875rem]" onClick={onByHand}>
          <PencilLine size={16} aria-hidden />
          Enter medicines by hand
        </Button>
      </div>
    </div>
  )
}
