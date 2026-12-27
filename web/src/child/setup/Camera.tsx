import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'

import CameraControls from './CameraControls'
import CameraFallback from './CameraFallback'
import { useCameraStream } from './useCameraStream'

interface Props {
  onPhoto: (photo: Blob) => void
  onClose: () => void
}

const JPEG_QUALITY = 0.9

/** Full-screen rear camera: frame the page, press the shutter, then retake or use it. */
export default function Camera({ onPhoto, onClose }: Props) {
  const video = useRef<HTMLVideoElement>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const { failed, ready, setReady } = useCameraStream(video)
  const [shot, setShot] = useState<{ blob: Blob; url: string } | null>(null)

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])
  useEffect(
    () => () => {
      if (shot) URL.revokeObjectURL(shot.url)
    },
    [shot],
  )

  function capture() {
    const source = video.current
    if (!source) return
    const canvas = document.createElement('canvas')
    canvas.width = source.videoWidth
    canvas.height = source.videoHeight
    canvas.getContext('2d')?.drawImage(source, 0, 0)
    canvas.toBlob((blob) => blob && setShot({ blob, url: URL.createObjectURL(blob) }), 'image/jpeg', JPEG_QUALITY)
  }

  return (
    <dialog
      ref={dialog}
      aria-label="Take a photo of the prescription"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className="fixed inset-0 m-0 h-full max-h-none w-full max-w-none on-dark border-0 bg-call-bg p-0 text-white"
    >
      <motion.div className="mx-auto flex h-full max-w-lg flex-col" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
        {failed ? (
          <CameraFallback onPhoto={onPhoto} onClose={onClose} />
        ) : (
          <>
            <p className="px-4 py-4 text-center font-semibold" aria-live="polite">
              {shot ? 'Can you read the writing?' : ready ? 'Fit the whole page in the frame' : 'Starting the camera…'}
            </p>
            <div className="relative min-h-0 flex-1">
              <video ref={video} autoPlay playsInline muted onLoadedData={() => setReady(true)} className="size-full object-contain" />
              {shot && <img src={shot.url} alt="The photo you just took" className="absolute inset-0 size-full bg-call-bg object-contain" />}
            </div>
            <CameraControls taken={Boolean(shot)} ready={ready} onShoot={capture} onClose={onClose} onRetake={() => setShot(null)} onUse={() => shot && onPhoto(shot.blob)} />
          </>
        )}
      </motion.div>
    </dialog>
  )
}
