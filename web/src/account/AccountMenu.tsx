import { CalendarClock, LogOut, Menu, MessagesSquare, Smartphone, Sparkles } from 'lucide-react'
import { AnimatePresence } from 'motion/react'
import { useEffect, useState, type FormEvent } from 'react'

import { api, isGuest } from '../api'
import Button from '../ui/Button'
import Field from '../ui/Field'
import Sheet from '../ui/Sheet'

const ITEM = '-mx-2 flex min-h-13 w-[calc(100%+1rem)] cursor-pointer items-center gap-3 rounded-[10px] px-2 text-left font-medium hover:bg-foil [&>svg]:box-content [&>svg]:shrink-0 [&>svg]:rounded-[10px] [&>svg]:bg-foil [&>svg]:p-2 [&>svg]:text-ink'

interface Props {
  onEdit?: () => void
  onMessages?: () => void
  phone?: { href: string; name: string } // the page that rings, where no real phone does
}

/** Everything that is not the home screen's one job. */
export default function AccountMenu({ onEdit, onMessages, phone }: Props) {
  const [username, setUsername] = useState('')
  const [open, setOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!isGuest) api.me().then((me) => setUsername(me.username), () => {}) // a sample's name means nothing
  }, [])

  function close() {
    setOpen(false)
    setDeleting(false)
    setPassword('')
    setError('')
  }

  async function remove(event: FormEvent) {
    event.preventDefault()
    if (!password) return setError('Type your password.')
    setBusy(true)
    setError('')
    try {
      await api.deleteMe(password)
    } catch (failure) {
      setError((failure as Error).message)
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="quiet" className="stay-menu -mr-3 size-12 px-0!" aria-haspopup="dialog" aria-label="Menu" onClick={() => setOpen(true)}>
        <Menu size={20} aria-hidden />
      </Button>
      <AnimatePresence>
        {open && (
          <Sheet title="Menu" onClose={close}>
            {/* confirming a deletion is the only thing on screen */}
            {!deleting && <ul>
              {onEdit && (
                <li>
                  <button type="button" className={ITEM} onClick={() => (close(), onEdit())}>
                    <CalendarClock size={18} strokeWidth={1.75} aria-hidden />
                    Edit schedule
                  </button>
                </li>
              )}
              {onMessages && (
                <li>
                  <button type="button" className={ITEM} onClick={() => (close(), onMessages())}>
                    <MessagesSquare size={18} strokeWidth={1.75} aria-hidden />
                    Messages
                  </button>
                </li>
              )}
              <li>
                <a href="/connect" className={ITEM}>
                  <Sparkles size={18} strokeWidth={1.75} aria-hidden />
                  Connect your AI agent
                </a>
              </li>
              {phone && (
                <li>
                  <a href={phone.href} target="_blank" rel="noopener" className={`${ITEM} wrap-anywhere`}>
                    <Smartphone size={18} strokeWidth={1.75} aria-hidden />
                    Open {phone.name ? `${phone.name}'s` : 'the'} phone page
                  </a>
                </li>
              )}
              <li>
                <button type="button" className={ITEM} onClick={() => void api.logOut()}>
                  <LogOut size={18} strokeWidth={1.75} aria-hidden />
                  {isGuest ? 'Leave the sample' : 'Log out'}
                </button>
              </li>
            </ul>}
            <div className={deleting ? '' : 'border-t border-line pt-3'}>
            {username && !deleting && (
              <p className="text-[0.875rem] text-muted">
                Signed in as <strong className="break-all font-medium">{username}</strong>
              </p>
            )}
            {isGuest ? (
              // leaving the sample lands on the sign-up form
              <Button variant="strong" className="w-full" onClick={() => void api.logOut()}>
                Sign up
              </Button>
            ) : !deleting ? (
              <Button variant="danger" className="-mx-2 min-h-11! w-[calc(100%+1rem)] justify-start! rounded-[10px]! px-2! text-[0.875rem]" onClick={() => setDeleting(true)}>
                Delete my account
              </Button>
            ) : (
              <form onSubmit={remove} noValidate className="space-y-4">
                <p className="text-pretty">This deletes your account, everyone you added, their medicines and all calls. It cannot be undone.</p>
                <input type="text" name="username" autoComplete="username" value={username} readOnly hidden />
                <Field label="Your password" error={error}>
                  {(control) => <input {...control} type="password" autoComplete="current-password" autoFocus maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} />}
                </Field>
                <Button type="submit" variant="danger" className="w-full ring-1 ring-inset ring-problem" disabled={busy}>
                  {busy ? 'Deleting…' : 'Delete everything'}
                </Button>
              </form>
            )}
            </div>
          </Sheet>
        )}
      </AnimatePresence>
    </>
  )
}
