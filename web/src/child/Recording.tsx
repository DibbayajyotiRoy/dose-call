import { Pause, Play } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { token } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import { hasRecording, loadRecording } from './recordingCache'

const BAR = 'flex h-12 items-center gap-3 rounded-full bg-foil pr-4 pl-1.5'
const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`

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
      {error && <Banner>{error}</Banner>}
      {url ? (
        <Player url={url} autoPlay={tapped} onPlaying={setPlaying} />
      ) : wanted ? (
        // the player's own shape while it loads, so nothing jumps when the sound arrives
        <p role="status" className={`${BAR} text-[0.875rem] text-muted motion-safe:animate-pulse`}>
          <span aria-hidden className="size-9 shrink-0 rounded-full bg-line" />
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

/** Our own player: one round button, a line to drag, the time. The browser's differs on every phone. */
function Player({ url, autoPlay, onPlaying }: { url: string; autoPlay: boolean; onPlaying: (playing: boolean) => void }) {
  const audio = useRef<HTMLAudioElement>(null)
  const [on, setOn] = useState(false)
  const [at, setAt] = useState(0)
  const [length, setLength] = useState(0) // 0 until known: some recordings only say once played through
  const playing = (now: boolean) => (setOn(now), onPlaying(now))
  const Icon = on ? Pause : Play

  return (
    <div role="group" aria-label="Call recording" className={BAR}>
      {/* autoplay only after a tap just now; if the browser refuses, the button is there */}
      <audio
        ref={audio}
        autoPlay={autoPlay}
        src={url}
        onPlay={() => playing(true)}
        onPause={() => playing(false)}
        onEnded={() => playing(false)}
        onTimeUpdate={(event) => setAt(event.currentTarget.currentTime)}
        onDurationChange={(event) => setLength(Number.isFinite(event.currentTarget.duration) ? event.currentTarget.duration : 0)}
      />
      <button type="button" aria-label={on ? 'Pause' : 'Play'} onClick={() => (on ? audio.current?.pause() : void audio.current?.play())} className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-full bg-ink text-white hover:bg-ink/85">
        <Icon size={16} fill="currentColor" aria-hidden />
      </button>
      <input
        type="range"
        aria-label="Position"
        min={0}
        max={length || Math.max(at, 1)}
        step={0.1}
        value={at}
        onChange={(event) => {
          if (audio.current) audio.current.currentTime = Number(event.target.value)
        }}
        className="h-1 min-w-0 flex-1 cursor-pointer accent-ink"
      />
      <span className="shrink-0 text-[0.8125rem] text-muted tabular-nums">
        {clock(at)}
        {length > 0 && ` / ${clock(length)}`}
      </span>
    </div>
  )
}
