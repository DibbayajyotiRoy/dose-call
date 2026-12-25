// The live call over AWS AppSync Events, for serverless hosting. The envelope and the handshake are
// described in app/events.py: the server's first ping means it is listening.

import type { CallSocket, Handlers } from './socket'
import type { ClientMessage, ServerMessage } from './protocol'
import { passcode } from '../../api'

const PUBLISH_INTERVAL_MS = 42 // AppSync allows 25 publishes a second per connection
const BATCH = 5 // events per publish
const GAP_MS = 500 // a missing event is given this long, then skipped
const PING_MS = 5000
const SILENCE_MS = 20000 // nothing from the server: it has gone

type Outgoing = { json: ClientMessage } | { audio: ArrayBuffer } | { close: true } | { ping: true }
interface Incoming {
  seq?: number
  json?: ServerMessage
  audio?: string
  close?: boolean
}

const toBase64 = (buffer: ArrayBuffer) => btoa(String.fromCharCode(...new Uint8Array(buffer)))
const fromBase64 = (text: string) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0)).buffer

/** Connect to the live call. */
export function openEventsSocket(callId: number, handlers: Handlers): CallSocket {
  const authorization = { host: import.meta.env.VITE_EVENTS_HTTP, 'x-api-key': import.meta.env.VITE_EVENTS_KEY }
  let ws: WebSocket | null = null
  let channel = ''
  let open = false
  let closed = false

  const queue: Outgoing[] = []
  let sentSeq = 0
  let sentAt = 0
  let flushing = 0 // timer of the next publish; 0 when none is due

  let next = 0 // the seq to deliver next
  const waiting = new Map<number, Incoming>()
  let gap = 0

  const flush = () => {
    flushing = 0
    if (ws?.readyState !== WebSocket.OPEN) return
    const events = queue.splice(0, BATCH).map((item) => {
      if ('ping' in item) return JSON.stringify(item)
      const body = 'audio' in item ? { audio: toBase64(item.audio) } : item
      return JSON.stringify({ seq: sentSeq++, ...body })
    })
    if (events.length) {
      sentAt = performance.now()
      ws.send(
        JSON.stringify({ type: 'publish', id: crypto.randomUUID(), channel: `${channel}/up`, events, authorization }),
      )
    }
    if (queue.length) schedule()
    else if (closed) ws.close()
  }
  const schedule = () => {
    flushing ||= window.setTimeout(flush, Math.max(0, sentAt + PUBLISH_INTERVAL_MS - performance.now()))
  }
  const publish = (item: Outgoing) => {
    queue.push(item)
    schedule()
  }

  const stop = () => {
    closed = true
    window.clearInterval(pinger)
    window.clearTimeout(watchdog)
    window.clearTimeout(gap)
  }

  const lost = (why: string) => {
    if (closed) return
    stop()
    console.info(`live: connection lost (${why})`)
    ws?.close()
    handlers.onClose()
  }

  const deliver = (event: Incoming) => {
    if (closed) return
    if (event.close) return lost('closed by the server')
    if (event.audio !== undefined) return handlers.onAudio(fromBase64(event.audio))
    if (event.json) handlers.onMessage(event.json)
  }

  const release = () => {
    const before = next
    for (let event = waiting.get(next); event; event = waiting.get(next)) {
      waiting.delete(next++)
      deliver(event)
    }
    if (next !== before || !waiting.size) {
      window.clearTimeout(gap)
      gap = 0
    }
    if (waiting.size && !gap && !closed) {
      gap = window.setTimeout(() => {
        gap = 0
        next = Math.min(...waiting.keys())
        release()
      }, GAP_MS)
    }
  }

  const heard = () => {
    window.clearTimeout(watchdog)
    watchdog = window.setTimeout(() => lost('silent'), SILENCE_MS)
  }

  const onEvent = (event: Incoming) => {
    if (closed) return
    heard()
    if (event.seq === undefined) {
      if (!open) {
        open = true
        handlers.onOpen()
      }
      return
    }
    if (event.seq < next) return
    waiting.set(event.seq, event)
    release()
  }

  const connect = async () => {
    const base = import.meta.env.VITE_API_URL ?? ''
    const response = await fetch(`${base}/api/calls/${callId}/live-start`, {
      method: 'POST',
      headers: { 'X-Passcode': passcode() },
    })
    if (!response.ok) throw new Error(`live-start ${response.status}`)
    channel = (await response.json()).channel
    if (closed) return

    const header = btoa(JSON.stringify(authorization)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
    ws = new WebSocket(`wss://${import.meta.env.VITE_EVENTS_REALTIME}/event/realtime`, [
      'aws-appsync-event-ws',
      `header-${header}`,
    ])
    ws.onopen = () => ws?.send(JSON.stringify({ type: 'connection_init' }))
    ws.onclose = (event) => lost(`${event.code}`)
    ws.onmessage = ({ data }) => {
      const message = JSON.parse(data)
      if (message.type === 'connection_ack') {
        ws?.send(
          JSON.stringify({ type: 'subscribe', id: crypto.randomUUID(), channel: `${channel}/down`, authorization }),
        )
      } else if (message.type === 'data') {
        // documented as a list, also seen as one string
        for (const text of [message.event].flat()) onEvent(JSON.parse(text))
      } else if (message.type === 'subscribe_error' || message.type === 'connection_error') {
        lost(message.type)
      } else if (message.type === 'publish_error') {
        console.warn('live: publish refused', JSON.stringify(message.errors))
      }
    }
  }

  const pinger = window.setInterval(() => open && publish({ ping: true }), PING_MS)
  let watchdog = 0
  heard()
  connect().catch((cause) => lost(cause.message))

  const isOpen = () => open && !closed && ws?.readyState === WebSocket.OPEN
  return {
    isOpen,
    send: (message) => {
      if (!isOpen()) return
      console.info('live send', JSON.stringify(message))
      publish({ json: message })
    },
    sendAudio: (chunk) => {
      if (isOpen()) publish({ audio: chunk })
    },
    close: () => {
      if (closed) return
      const listening = isOpen()
      stop()
      if (listening) publish({ close: true }) // flush() closes the socket once it is out
      else ws?.close()
    },
  }
}
