import type { Call } from '../api'

/** A small muted mark on calls that rang the parent's phone; browser calls get no mark. */
export default function PhoneCallTag({ channel }: { channel: Call['channel'] }) {
  if (channel !== 'phone') return null
  return <span className="text-muted">Phone call</span>
}
