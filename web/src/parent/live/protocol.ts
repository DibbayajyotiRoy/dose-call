// The messages of WS /api/calls/{id}/live. Binary frames carry PCM16 audio in both directions.
// Over AppSync Events (eventsSocket.ts) the same messages travel inside envelopes.

export type ClientMessage =
  | { type: 'start' }
  | { type: 'playback_done'; turn: number }
  | { type: 'done_speaking' }
  | { type: 'mute'; on: boolean }
  | { type: 'hangup' }

export interface PcmFormat {
  encoding: 'pcm_s16le'
  sample_rate: number
  channels?: number
}

/** Server-side milliseconds for one agent utterance. */
export interface LiveTimings {
  stt_ms?: number
  llm_ms?: number
  tts_first_ms?: number
  total_ms?: number
}

export type ErrorCode = 'busy' | 'connection' | 'unavailable'

export type ServerMessage =
  | { type: 'ready'; audio: PcmFormat; mic: PcmFormat; barge_in: boolean }
  | { type: 'agent'; turn: number; text: string; final: boolean }
  | { type: 'audio_end'; turn: number; timings: LiveTimings }
  | { type: 'listening'; turn: number }
  /** The parent talked over agent line `turn`: drop the rest of it. */
  | { type: 'interrupt'; turn: number }
  | { type: 'speech_start' }
  | { type: 'partial'; text: string }
  | { type: 'parent'; turn: number; text: string }
  | { type: 'thinking' }
  | { type: 'ended'; outcome: 'taken' | 'not_yet' | 'problem' | 'unanswered'; message: string }
  | { type: 'error'; code: ErrorCode; message: string }
