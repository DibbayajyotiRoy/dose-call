// The last recording played, held in this page's memory and nowhere else: a refresh forgets it.
import { api, ApiError, currentPerson } from '../api'

let kept: { key: string; url: Promise<string> } | null = null

const keyOf = (id: number) => `${currentPerson()}:${id}` // two people's calls may share a number

function forget() {
  kept?.url.then(URL.revokeObjectURL, () => {})
  kept = null
}

// Leaving, reloading and signing out (which reloads) all come through here.
window.addEventListener('pagehide', (event) => {
  if (!event.persisted) forget()
})

export const hasRecording = (id: number) => kept?.key === keyOf(id)

/** An object URL for the call's audio, fetched once while it stays the latest one asked for. */
export function loadRecording(id: number): Promise<string> {
  const key = keyOf(id)
  if (kept?.key === key) return kept.url
  forget()
  const url = api.recording(id).then(
    (audio) => URL.createObjectURL(audio),
    (failure: Error) => {
      if (kept?.url === url) kept = null // so that trying again fetches again
      throw failure instanceof ApiError ? failure : new Error('Could not load the recording. Please try again.')
    },
  )
  kept = { key, url }
  return url
}
