// The one place the frontend talks to the server. Every screen imports from here.

export type Outcome = 'taken' | 'not_yet' | 'problem' | 'unanswered'
export type CallStatus = 'ringing' | 'active' | 'done' | 'unanswered'

export interface Medicine {
  name: string // as printed on the strip, e.g. "Amlodipine"
  dose: string // e.g. "5 mg"
  purpose: string // what the family calls it, e.g. "blood pressure"; this is what the parent hears
  times: string[] // "HH:MM", 24h
  notes: string
}

/** What the child saves. */
export interface SetupInput {
  child_name: string // what the call says it's from, e.g. "Riya"; "" when blank
  parent_name: string
  lang: string // BCP-47, e.g. "bn-IN"
  phone: string
  medicines: Medicine[]
}

export interface Setup extends SetupInput {
  setup_saved_at: string | null // "YYYY-MM-DD HH:MM:SS", server local time
}

export interface Language {
  code: string
  label: string
}

export interface Call {
  id: number
  channel: 'browser' | 'phone'
  date: string // YYYY-MM-DD
  dose_time: string // HH:MM
  medicines: string
  status: CallStatus
  outcome: Outcome | null
  message: string | null
  created_at: string // "YYYY-MM-DD HH:MM:SS", server local time
  callback_at: string | null // when the parent will be rung again, same format
}

export interface TranscriptLine {
  role: 'agent' | 'parent'
  text: string
  en?: string // automatic English translation of a parent line; may arrive after the call ends
}

/** A call with everything that was said, as returned by the trace route. */
export interface CallDetail extends Call {
  transcript: TranscriptLine[]
}

export interface IncomingCall {
  id: number
  parent_name: string
  lang: string // the parent's language, e.g. "bn-IN"
}

/** What the browser measured for one turn; sent back so slow or failed turns can be diagnosed. */
export interface ClientTiming {
  turn: number
  record_ms: number // how long the microphone recorded
  speech_detected: boolean
  audio_bytes: number
  round_trip_ms: number // parent turn heard -> reply audio started
  silence_to_audio_ms: number // parent stopped speaking -> agent audio started (what the parent feels)
}

export interface CallEvent {
  id: number
  call_id: number
  turn: number
  step: string // extract | stt | llm | tts | turn_total | client
  ms: number
  ok: boolean
  detail: string
  created_at: string
}

/** The server's plain answer to "what happened to this call, and why?" */
export interface Diagnosis {
  verdict: string
  step: string // where it stopped
  check: string // what to look at next
}

/** Phone settings still missing, by name; values are never sent. */
export interface PhoneConfig {
  ready: boolean
  missing: string[]
}

export interface StepStats {
  step: string
  count: number
  errors: number
  p50_ms: number
  p95_ms: number
  max_ms: number
}

export interface Metrics {
  steps: StepStats[]
  recent_errors: CallEvent[]
  recent_calls: Call[]
}

export interface Health {
  ok: boolean
  sarvam_key: boolean
  phone: boolean // true when the server can ring the parent's phone number
}

const BASE = import.meta.env.VITE_API_URL ?? ''

// A public server asks for a passcode. A link can carry it (?key=...), so the link just works.
const KEY = 'dose-call-key'
const fromLink = new URLSearchParams(window.location.search).get('key')
if (fromLink) localStorage.setItem(KEY, fromLink)
export const passcode = (): string => localStorage.getItem(KEY) ?? ''

/** Thrown for any failed request; `message` is safe to show to the user. */
export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(BASE + path, { ...init, headers: { ...init?.headers, 'X-Passcode': passcode() } })
  } catch {
    throw new ApiError(0, 'Could not reach the server. Check your connection and try again.')
  }
  if (response.status === 401) {
    const entered = window.prompt('Passcode for this Dose Call demo')
    if (entered) {
      localStorage.setItem(KEY, entered.trim())
      window.location.reload()
    }
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = typeof body?.detail === 'string' ? body.detail : 'Something went wrong. Please try again.'
    console.warn('api', init?.method ?? 'GET', path, response.status, detail)
    throw new ApiError(response.status, detail)
  }
  console.info('api', init?.method ?? 'GET', path, response.status)
  return body as T
}

const json = (method: string, data?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: data === undefined ? undefined : JSON.stringify(data),
})

const MAX_UPLOAD_BYTES = 3_000_000 // the hosted server refuses requests over about 4 MB
const MAX_PHOTO_SIDE = 2400 // pixels: still easy to read a prescription at this size

/** A big photo, redrawn smaller as a JPEG. Anything else (small files, PDFs) is sent as it is. */
async function shrink(file: Blob): Promise<Blob> {
  if (file.size <= MAX_UPLOAD_BYTES || !file.type.startsWith('image/')) return file
  try {
    const photo = await createImageBitmap(file)
    const scale = Math.min(1, MAX_PHOTO_SIDE / Math.max(photo.width, photo.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(photo.width * scale)
    canvas.height = Math.round(photo.height * scale)
    canvas.getContext('2d')?.drawImage(photo, 0, 0, canvas.width, canvas.height)
    const small = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/jpeg', 0.85))
    return small ?? file
  } catch {
    return file // a format the browser cannot draw: let the server answer
  }
}

function form(field: string, file: Blob, filename: string): RequestInit {
  const data = new FormData()
  data.append(field, file, filename)
  return { method: 'POST', body: data }
}

export const api = {
  health: () => request<Health>('/api/health'),
  languages: () => request<Language[]>('/api/languages'),

  getSetup: () => request<Setup>('/api/setup'),
  saveSetup: (setup: SetupInput) => request<Setup>('/api/setup', json('PUT', setup)),
  readPrescription: async (file: Blob, filename: string) =>
    request<{ medicines: Medicine[] }>('/api/prescription', form('file', await shrink(file), filename)),

  week: () => request<{ calls: Call[] }>('/api/week'),
  callNow: () => request<{ call_id: number }>('/api/calls', json('POST')),

  incoming: () => request<{ call: IncomingCall | null }>('/api/parent/incoming'),
  decline: (id: number) => request<{ ok: true }>(`/api/calls/${id}/decline`, json('POST')),
  hangUp: (id: number) => request<{ ok: true }>(`/api/calls/${id}/hangup`, json('POST')),
  reportTiming: (id: number, timing: ClientTiming) =>
    request<{ ok: true }>(`/api/calls/${id}/client-timing`, json('POST', timing)),

  metrics: () => request<Metrics>('/api/metrics'),
  trace: (id: number) =>
    request<{ call: CallDetail; events: CallEvent[]; diagnosis: Diagnosis }>(`/api/calls/${id}/trace`),
  phoneConfig: () => request<PhoneConfig>('/api/config/phone'),
}
