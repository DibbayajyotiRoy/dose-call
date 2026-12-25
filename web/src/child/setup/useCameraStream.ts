import { useEffect, useState, type RefObject } from 'react'

/** Plays the rear camera into `video` for as long as the component is mounted. */
export function useCameraStream(video: RefObject<HTMLVideoElement | null>) {
  const [failed, setFailed] = useState(false)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    let stream: MediaStream | null = null
    let closed = false
    const stop = () => stream?.getTracks().forEach((track) => track.stop())
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1440 } }, audio: false })
      .then((granted) => {
        stream = granted
        if (closed) stop()
        else if (video.current) video.current.srcObject = granted
      })
      .catch((error: unknown) => {
        console.warn('camera unavailable', error)
        if (!closed) setFailed(true)
      })
    return () => {
      closed = true
      stop()
    }
  }, [video])

  return { failed, ready, setReady }
}
