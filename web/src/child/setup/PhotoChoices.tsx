import { Camera, FileText, ImageUp, Keyboard } from 'lucide-react'
import { useRef, type ChangeEvent } from 'react'

import Banner from '../../ui/Banner'
import Button from '../../ui/Button'
import ChoiceTile from './ChoiceTile'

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
      <div className="grid grid-cols-2 gap-3">
        <ChoiceTile icon={Camera} label="Take a photo" hint="Use your camera" primary onClick={takePhoto} />
        <ChoiceTile icon={ImageUp} label="Upload a photo" hint="Photo or PDF" onClick={() => upload.current?.click()} />
      </div>
      <input ref={upload} type="file" accept="image/*,application/pdf" onChange={picked} hidden />
      <input ref={phoneCamera} type="file" accept="image/*" capture="environment" onChange={picked} hidden />
      <div className="flex flex-col items-center gap-2">
        <Button variant="soft" className="w-full" onClick={onSample}>
          <FileText size={20} aria-hidden />
          Try a sample prescription
        </Button>
        <Button variant="quiet" className="font-medium text-muted" onClick={onByHand}>
          <Keyboard size={18} aria-hidden />
          Enter medicines by hand
        </Button>
      </div>
    </div>
  )
}
