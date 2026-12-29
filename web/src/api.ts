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

export const RELATIONS = ['mother', 'father', 'grandmother', 'grandfather', 'wife', 'husband', 'sister', 'brother', 'daughter', 'son', 'other'] as const
export type Relation = (typeof RELATIONS)[number]

/** One of the up to five people an account looks after. */
export interface Person {
  id: string // "1".."5"
  name: string
  relation: Relation
  set_up: boolean
  live: boolean // ringing or on a call
  urgent: { id: number; created_at: string } | null
  today: Outcome | null
}

/** What the child saves. */
export interface SetupInput {
  child_name: string // what the call says it's from, e.g. "Riya"; "" when blank
  parent_name: string
  lang: string // BCP-47, e.g. "bn-IN"
  phone: string
  child_phone?: string // where an urgent call is put through to; missing from an older server
  medicines: Medicine[]
  relation?: Relation // not sent: the saved one stays
}

export interface Setup extends SetupInput {
  person?: string // the slot this setup belongs to
  setup_saved_at: string | null // "YYYY-MM-DD HH:MM:SS", server local time
  stopped?: Stopped | null // no scheduled calls; missing from an older server
}

export interface Stopped {
  until: string | null // the first day with calls again, YYYY-MM-DD; null until started by hand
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
  has_recording: boolean // a real phone call whose audio can be fetched
  answered_at: string | null // when they picked up; a phone call stays "ringing" until its result is in
  urgent?: boolean | null
  mood?: 'calm' | 'happy' | 'sad' | 'worried' | 'upset' | 'unwell' | null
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

export interface Me {
  username: string
  phone_calls_left_today: number
}

export interface Note {
  text: string
  created_at: string
  delivered_at: string | null // when the parent heard it, same format
}

/** What the owner sees; never anything said, taken or typed. */
export interface Usage {
  totals: { accounts: number; active_today: number; phone_calls_today: number; browser_calls_today: number; prescriptions_today: number; guests?: number }
  limits: { phone_calls_per_day: number }
  accounts: {
    username: string
    guest?: boolean
    joined_at: string
    last_seen_at: string | null
    region: string | null
    device: string | null
    from: string | null
    logins: number
    prescriptions: number
    phone_calls: number
    browser_calls: number
    agent_uses?: number
    notes?: number
    parent_lang: string | null
    people?: number
    phone_masked: string | null
  }[]
  recent: { at: string; username: string; action: string; region: string | null; device: string | null }[]
}

const BASE = import.meta.env.VITE_API_URL ?? ''

/** Where an AI agent connects. */
export const MCP_URL = `${BASE || window.location.origin}/mcp`

const TOKEN = 'dose-call-token'
const FROM = 'dose-call-from' // who shared the link, kept until sign-up
export const token = (): string => localStorage.getItem(TOKEN) ?? ''
// A sample family's account can only be made here, so the browser knows it is one without asking.
const GUEST = 'dose-call-guest'
export const isGuest = localStorage.getItem(GUEST) === '1' // signing in or out reloads

const link = new URL(window.location.href)
const from = link.searchParams.get('from')
if (from && /^[a-z0-9_-]{1,30}$/.test(from)) sessionStorage.setItem(FROM, from)
if (link.searchParams.has('key')) {
  link.searchParams.delete('key') // an old passcode link
  window.history.replaceState(null, '', link)
}

// Whose setup, calls and notes are asked for: ?person= on the phone page, the chosen one on the
// home screen. "" leaves it to the server, which takes the account's first person.
let person = /^[1-5]$/.test(link.searchParams.get('person') ?? '') ? link.searchParams.get('person')! : ''
export const setPerson = (id: string) => {
  person = id
}
export const currentPerson = () => person
const PER_PERSON = /\/api\/(setup|stop|calls|parent|week|note|metrics|config)\b/

/** The path with its person, unless it names one already or is the whole account's. */
export const scoped = (path: string, who = person) =>
  who && PER_PERSON.test(path) && !path.includes('person=') ? `${path}${path.includes('?') ? '&' : '?'}person=${who}` : path

// Signing in or out reloads the page, so nothing of the former account stays in memory. The token
// (and which person was last looked at) is all the browser stores.
function setToken(value: string, guest = false) {
  if (guest) localStorage.setItem(GUEST, '1')
  else localStorage.removeItem(GUEST)
  if (value) localStorage.setItem(TOKEN, value)
  else localStorage.removeItem(TOKEN)
  window.location.reload()
}

// Signed in or out in another tab.
window.addEventListener('storage', (event) => {
  if (event.key === TOKEN || event.key === null) window.location.reload()
})

/** Thrown for any failed request; `message` is safe to show to the user. */
export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** An ok response, or an ApiError. `keepSession`: a 401 here is about what was typed, not about the sign-in. */
async function send(to: string, init?: RequestInit, keepSession = false): Promise<Response> {
  const path = scoped(to)
  const sent = token()
  let response: Response
  try {
    response = await fetch(BASE + path, { ...init, headers: { ...init?.headers, ...(sent && { Authorization: `Bearer ${sent}` }) } })
  } catch {
    throw new ApiError(0, 'Could not reach the server. Check your connection and try again.')
  }
  // The one place an ended session is noticed. Only the first of several failures finds its token still stored.
  if (response.status === 401 && !keepSession && sent && sent === token()) setToken('')
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === 'string' ? body.detail : 'Something went wrong. Please try again.'
    console.warn('api', init?.method ?? 'GET', path, response.status, detail)
    throw new ApiError(response.status, detail)
  }
  console.info('api', init?.method ?? 'GET', path, response.status)
  return response
}

const request = async <T>(path: string, init?: RequestInit, keepSession = false): Promise<T> =>
  (await send(path, init, keepSession)).json().catch(() => null) as Promise<T>

/** A call's audio, which comes in slices small enough for the hosted server to send. */
async function recording(id: number): Promise<Blob> {
  const who = person // every slice from the same person, even if another is chosen meanwhile
  const slice = (part: number) => send(scoped(`/api/calls/${id}/recording?part=${part}`, who))
  const first = await slice(0)
  const total = Number(first.headers.get('X-Parts'))
  if (!(total >= 1)) throw new ApiError(first.status, 'Could not load the recording. Please try again.') // never play half a call
  const parts = [await first.blob()]
  for (let part = 1; part < total; part++) parts.push(await (await slice(part)).blob())
  return new Blob(parts, { type: 'audio/wav' })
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

async function signIn(path: string, username: string, password: string) {
  const session = await request<{ token: string }>(
    path,
    json('POST', { username, password, from: sessionStorage.getItem(FROM) ?? undefined, tz: Intl.DateTimeFormat().resolvedOptions().timeZone }),
  )
  if (path === '/api/accounts') sessionStorage.removeItem(FROM)
  setToken(session.token)
}

async function trySample() {
  const session = await request<{ token: string }>(
    '/api/guest',
    json('POST', { from: sessionStorage.getItem(FROM) ?? undefined, tz: Intl.DateTimeFormat().resolvedOptions().timeZone }),
  )
  localStorage.removeItem('dose-call-person') // start on the sample's first person
  setToken(session.token, true)
}

export const api = {
  trySample,
  signUp: (username: string, password: string) => signIn('/api/accounts', username, password),
  logIn: (username: string, password: string) => signIn('/api/login', username, password),
  logOut: () =>
    request('/api/logout', json('POST'))
      .catch(() => {}) // signing out here must work even when the server cannot be reached
      .then(() => setToken('')),
  me: () => request<Me>('/api/me'),
  deleteMe: async (password: string) => {
    await request('/api/me', json('DELETE', { password }), true)
    setToken('')
  },
  agentKey: () => request<{ created_at: string | null }>('/api/agent-key'),
  createAgentKey: () => request<{ key: string; created_at: string }>('/api/agent-key', json('POST')),
  removeAgentKey: () => request<{ ok: true }>('/api/agent-key', json('DELETE')),
  usage: (adminKey: string) => request<Usage>('/api/admin/usage?days=7', { headers: { 'X-Admin-Key': adminKey } }),
  recording,
  liveStart: (id: number) => request<{ channel: string }>(`/api/calls/${id}/live-start`, { method: 'POST' }),

  getNote: () => request<{ note: Note | null }>('/api/note'),
  saveNote: (text: string) => request<{ note: Note | null }>('/api/note', json('PUT', { text })),
  removeNote: () => request<{ note: null }>('/api/note', json('DELETE')),
  dictateNote: (wav: Blob) => request<{ text: string }>('/api/note/dictate', form('file', wav, 'note.wav')),
  weekSummary: () => request<{ summary: string | null }>('/api/week/summary'),

  health: () => request<Health>('/api/health'),
  languages: () => request<Language[]>('/api/languages'),

  /** `who`: someone other than the person on screen. */
  getSetup: (who?: string) => request<Setup>(who ? `/api/setup?person=${who}` : '/api/setup'),
  // `add`: a new person, created by this very save
  saveSetup: (setup: SetupInput & { consent: boolean }, add = false) => request<Setup>(add ? '/api/setup?person=new' : '/api/setup', json('PUT', setup)),
  people: () => request<{ max: number; people: Person[] }>('/api/people'),
  stopCalls: (days: number | null) => request<{ stopped: Stopped | null }>('/api/stop', json('PUT', { days })),
  startCalls: () => request<{ stopped: null }>('/api/stop', { method: 'DELETE' }),
  removePerson: (id: string) => send(`/api/people/${id}`, { method: 'DELETE' }),
  readPrescription: async (file: Blob, filename: string) =>
    request<{ medicines: Medicine[] }>('/api/prescription', form('file', await shrink(file), filename)),

  week: (who?: string) => request<{ calls: Call[] }>(who ? `/api/week?person=${who}` : '/api/week'),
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
