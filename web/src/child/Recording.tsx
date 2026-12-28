import { Play } from 'lucide-react'
import { useEffect, useState } from 'react'

import { token } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import { hasRecording, loadRecording } from './recordingCache'

/** Play a phone call's recording. Nothing is fetched until the tap. */
export default function Recording({ id, start = false }: { id: number; start?: boolean }) {
  const [wanted, setWanted] = useState(() => start || hasRecording(id)) // already loaded: show the player again
  const [tapped, setTapped] = useState(start)
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [playing, setPlaying] = useState(false)

  useEffect(() => {
    if (!wanted) return
    let current = true
    loadRecording(id).then(
      (loaded) => current && setUrl(loaded),
      (failure: Error) => {
        if (!current) return
        setError(failure.message)
        setWanted(false)
      },
    )
    return () => {
      current = false
    }
  }, [id, wanted])

  // Ask before a refresh cuts the sound off; only while it plays, and never in the way of signing out.
  useEffect(() => {
    if (!playing) return
    const session = token()
    const ask = (event: BeforeUnloadEvent) => {
      if (token() === session) event.preventDefault()
    }
    window.addEventListener('beforeunload', ask)
    return () => window.removeEventListener('beforeunload', ask)
  }, [playing])

  function play() {
    setError('')
    setTapped(true)
    setWanted(true)
  }

  return (
    <section aria-label="Recording" className="space-y-3">
      <p role="alert" className="text-[0.875rem] leading-snug text-muted">
        Refreshing or closing this page removes the recording. You can load it again from here.
      </p>
      {error && <Banner>{error}</Banner>}
      {url ? (
        // autoplay only after a tap just now; if the browser refuses, the controls are there
        <audio controls autoPlay={tapped} src={url} aria-label="Call recording" className="w-full" onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} />
      ) : wanted ? (
        <p role="status" className="text-muted">
          Loading the recording…
        </p>
      ) : (
        <Button variant="secondary" className="w-full" onClick={play}>
          <Play size={18} aria-hidden />
          {error ? 'Try again' : 'Play recording'}
        </Button>
      )}
    </section>
  )
}
