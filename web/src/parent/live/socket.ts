// A typed connection for one call: a direct WebSocket, or AppSync Events when the build names one.

import type { ClientMessage, ServerMessage } from './protocol'
import { scoped, token } from '../../api'
import { openEventsSocket } from './eventsSocket'

export interface Handlers {
  onOpen: () => void
  onMessage: (message: ServerMessage) => void
  onAudio: (chunk: ArrayBuffer) => void
  /** The connection dropped or never opened; not called after `close()`. */
  onClose: () => void
}

export interface CallSocket {
  isOpen: () => boolean
  /** Dropped silently unless the socket is open. */
  send: (message: ClientMessage) => void
  sendAudio: (chunk: ArrayBuffer) => void
  close: () => void
}

function liveUrl(callId: number): URL {
  const url = new URL(`${import.meta.env.VITE_API_URL ?? ''}${scoped(`/api/calls/${callId}/live`)}`, window.location.href)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.searchParams.set('token', token())
  return url
}

/** Connect to the live call. */
export function openCallSocket(callId: number, handlers: Handlers): CallSocket {
  if (import.meta.env.VITE_EVENTS_REALTIME) return openEventsSocket(callId, handlers)
  const ws = new WebSocket(liveUrl(callId))
  ws.binaryType = 'arraybuffer'
  let closed = false

  ws.onopen = () => handlers.onOpen()
  ws.onmessage = ({ data }) => {
    if (closed) return
    if (data instanceof ArrayBuffer) return handlers.onAudio(data)
    let message: ServerMessage
    try {
      message = JSON.parse(data)
    } catch {
      return console.warn('live: unreadable message')
    }
    handlers.onMessage(message)
  }
  ws.onclose = (event) => {
    if (closed) return
    closed = true
    console.info(`live: socket closed (${event.code})`)
    handlers.onClose()
  }

  const isOpen = () => ws.readyState === WebSocket.OPEN
  return {
    isOpen,
    send: (message) => {
      if (!isOpen()) return
      console.info('live send', JSON.stringify(message))
      ws.send(JSON.stringify(message))
    },
    sendAudio: (chunk) => {
      if (isOpen()) ws.send(chunk)
    },
    close: () => {
      closed = true
      ws.close()
    },
  }
}
