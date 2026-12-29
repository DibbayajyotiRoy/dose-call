import { Mic } from 'lucide-react'
import { AnimatePresence } from 'motion/react'
import { useEffect, useRef, useState, type FormEvent } from 'react'

import { api, type Note } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import { CONTROL_CLASS } from '../ui/Field'
import { clock, dayName, parseStamp } from '../ui/format'
import Sheet from '../ui/Sheet'
import { MAX_SECONDS, useRecorder } from './useRecorder'

const MAX_LENGTH = 200
const NOTHING_HEARD = "We didn't hear anything. Try again, or type it."

type Mode = 'rest' | 'view' | 'asking' | 'writing' | 'edit' | 'saving'

/** "at 8:02 PM", with the day when it was not today. */
function when(stamp: string) {
  const day = dayName(stamp.split(' ')[0])
  const at = `at ${clock(parseStamp(stamp).toTimeString().slice(0, 5))}`
  return day === 'Today' ? at : day === 'Yesterday' ? `${at} yesterday` : `${at} on ${day}`
}

/** A note from the child, said or typed, that the next call passes on. */
export default function NoteBox({ name, finished }: { name: string; finished: string }) {
  const [note, setNote] = useState<Note | null>()
  const [loadError, setLoadError] = useState('')
  const [mode, setMode] = useState<Mode>('rest')
  const [draft, setDraft] = useState('')
  const [error, setError] = useState('')
  const [tries, setTries] = useState(0)
  const attempt = useRef(0) // Cancel makes a late transcript stale
  const box = useRef<HTMLTextAreaElement>(null)

  // asked again when a call finishes: that is when a note gets delivered
  useEffect(() => {
    let current = true
    api.getNote().then(
      (result) => {
        if (!current) return
        setNote(result.note)
        setLoadError('')
      },
      (failure: Error) => current && setLoadError(failure.message),
    )
    return () => {
      current = false
    }
  }, [finished, tries])

  const recorder = useRecorder(async (wav) => {
    const mine = attempt.current
    if (!wav) return fail(NOTHING_HEARD)
    setMode('writing')
    try {
      const { text } = await api.dictateNote(wav)
      if (mine !== attempt.current) return
      if (!text.trim()) return fail(NOTHING_HEARD)
      setError('')
      setDraft(text.slice(0, MAX_LENGTH))
      setMode('edit')
    } catch (failure) {
      if (mine === attempt.current) fail((failure as Error).message)
    }
  })

  /** Every failure lands in the editor, where typing always works. */
  function fail(message: string) {
    setError(message)
    setMode('edit')
  }

  useEffect(() => {
    if (mode === 'edit') box.current?.focus()
  }, [mode])

  async function record() {
    attempt.current += 1
    setError('')
    setMode('asking')
    try {
      await recorder.start()
    } catch (cause) {
      console.warn('microphone unavailable:', cause)
      fail(cause instanceof DOMException && cause.name === 'NotAllowedError' ? 'The microphone is blocked. Allow it in your browser, or type the note.' : "We couldn't use a microphone here. Type the note.")
    }
  }

  function type(text = '') {
    setDraft(text)
    setError('')
    setMode('edit')
  }

  function cancel() {
    attempt.current += 1
    recorder.cancel()
    setDraft('')
    setError('')
    setMode('rest')
  }

  async function change(action: () => Promise<{ note: Note | null }>, back: Mode) {
    setError('')
    setMode('saving')
    try {
      setNote((await action()).note)
      setDraft('')
      setMode('rest')
    } catch (failure) {
      setError((failure as Error).message) // a 422 says why the note was refused
      setMode(back)
    }
  }

  function save(event: FormEvent) {
    event.preventDefault()
    const text = draft.trim()
    if (!text) return setError('Write the note first.')
    void change(() => api.saveNote(text), 'edit')
  }

  const saving = mode === 'saving'
  const pending = note && !note.delivered_at
  const typeInstead = (
    <Button
      variant="quiet"
      className="w-full"
      onClick={() => {
        attempt.current += 1
        recorder.cancel()
        type(draft)
      }}
    >
      Type it instead
    </Button>
  )

  // what is being said or typed lives in a sheet, so the page never grows
  let editor
  if (recorder.recording) {
    editor = (
      <>
        <p className="flex items-baseline gap-3">
          <span role="status" className="font-medium">
            Recording
          </span>
          <span className="text-3xl font-semibold tabular-nums">0:{String(recorder.seconds).padStart(2, '0')}</span>
          <span className="text-muted tabular-nums">of 0:{MAX_SECONDS}</span>
        </p>
        <div aria-hidden className="h-1 bg-foil">
          <div className="h-full bg-ink transition-[width] duration-1000 ease-linear" style={{ width: `${(recorder.seconds / MAX_SECONDS) * 100}%` }} />
        </div>
        <Button variant="strong" autoFocus className="min-h-14 w-full" onClick={recorder.stop}>
          Stop
        </Button>
        {typeInstead}
      </>
    )
  } else if (mode === 'asking' || mode === 'writing') {
    editor = (
      <>
        <p role="status">{mode === 'asking' ? 'Allow the microphone…' : 'Writing it down…'}</p>
        {typeInstead}
      </>
    )
  } else if (note && (mode === 'view' || (saving && !draft))) {
    editor = (
      <>
        <p className="text-[0.875rem] text-muted">{note.delivered_at ? `${name} heard this ${when(note.delivered_at)}.` : `We'll tell ${name} on the next call:`}</p>
        <p className="text-lg font-medium leading-snug wrap-break-word">“{note.text}”</p>
        {error && <Banner>{error}</Banner>}
        {pending ? (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" className="flex-1" disabled={saving} onClick={() => type(note.text)}>
              Change
            </Button>
            <Button variant="danger" className="flex-1" disabled={saving} onClick={() => void change(api.removeNote, 'view')}>
              {saving ? 'Removing…' : 'Remove'}
            </Button>
          </div>
        ) : (
          <Button variant="strong" className="w-full" onClick={() => void record()}>
            <Mic size={20} aria-hidden />
            Leave a new note
          </Button>
        )}
      </>
    )
  } else if (mode === 'edit' || (saving && draft)) {
    editor = (
      <form onSubmit={save} noValidate>
        <label htmlFor="note" className="mb-1 block font-medium">
          Your note for {name}
        </label>
        <textarea
          id="note"
          ref={box}
          rows={3}
          maxLength={MAX_LENGTH}
          value={draft}
          aria-invalid={Boolean(error)}
          aria-describedby="note-error"
          onChange={(e) => setDraft(e.target.value)}
          className={`${CONTROL_CLASS} block py-2 leading-snug`}
        />
        <div className="mt-1 flex items-start justify-between gap-3">
          <p id="note-error" role="alert" className="text-[0.875rem] font-medium leading-snug text-problem">
            {error}
          </p>
          <span className="shrink-0 text-[0.875rem] text-muted tabular-nums">
            {draft.length}/{MAX_LENGTH}
          </span>
        </div>
        <Button type="submit" variant="strong" className="mt-2 w-full" disabled={saving}>
          {saving ? 'Saving…' : `Tell ${name} on the next call`}
        </Button>
        <Button variant="quiet" className="mt-1 px-2" onClick={() => void record()} disabled={saving}>
          <Mic size={20} aria-hidden />
          Say it instead
        </Button>
      </form>
    )
  }

  // one quiet control on the page; everything else is in the sheet
  let row
  if (note === undefined) {
    row = loadError ? (
      <>
        <Banner>{loadError}</Banner>
        <Button variant="secondary" className="mt-2" onClick={() => setTries(tries + 1)}>
          Try again
        </Button>
      </>
    ) : (
      <p role="status" className="late flex min-h-11 items-center px-3 text-[0.875rem] text-muted">
        Loading your note…
      </p>
    )
  } else {
    row = (
      <Button variant="quiet" className="min-h-11 max-w-full justify-start! px-3! text-left text-[0.875rem]" aria-haspopup="dialog" aria-label={note ? undefined : 'Leave a note'} onClick={() => (note ? setMode('view') : void record())}>
        <Mic size={16} className="shrink-0" aria-hidden />
        <span aria-live="polite" className={note ? 'line-clamp-1 min-w-0 break-all' : 'min-w-0'}>
          {!note ? 'Note' : pending ? `Note: “${note.text}”` : `${name} heard your note ${when(note.delivered_at!)}`}
        </span>
      </Button>
    )
  }

  return (
    <section aria-label={`Note for ${name}`}>
      {row}
      <AnimatePresence>
        {editor && (
          <Sheet title={`Note for ${name}`} onClose={cancel}>
            <div key={recorder.recording ? 'recording' : mode === 'saving' ? (draft ? 'edit' : 'view') : mode} className="enter space-y-5">
              {mode !== 'view' && <p className="text-pretty text-muted">Say or type a message. The AI tells {name} on the next call.</p>}
              {editor}
            </div>
          </Sheet>
        )}
      </AnimatePresence>
    </section>
  )
}
