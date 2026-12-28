import { Menu } from 'lucide-react'
import { AnimatePresence } from 'motion/react'
import { useEffect, useState, type FormEvent } from 'react'

import { api, isGuest } from '../api'
import Button from '../ui/Button'
import Field from '../ui/Field'
import Sheet from '../ui/Sheet'

const ITEM = 'flex min-h-12 w-full cursor-pointer items-center text-left font-semibold'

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
      <Button variant="quiet" className="-mr-3 size-12 px-0!" aria-haspopup="dialog" aria-label="Menu" onClick={() => setOpen(true)}>
        <Menu size={26} aria-hidden />
      </Button>
      <AnimatePresence>
        {open && (
          <Sheet title="Menu" onClose={close}>
            <ul className="divide-y divide-line">
              {onEdit && (
                <li>
                  <button type="button" className={ITEM} onClick={() => (close(), onEdit())}>
                    Edit schedule
                  </button>
                </li>
              )}
              {onMessages && (
                <li>
                  <button type="button" className={ITEM} onClick={() => (close(), onMessages())}>
                    Messages
                  </button>
                </li>
              )}
              <li>
                <a href="/connect" className={ITEM}>
                  Connect your AI agent
                </a>
              </li>
              {phone && (
                <li>
                  <a href={phone.href} target="_blank" rel="noopener" className={`${ITEM} wrap-anywhere`}>
                    Open {phone.name ? `${phone.name}'s` : 'the'} phone page
                  </a>
                </li>
              )}
              <li>
                <button type="button" className={ITEM} onClick={() => void api.logOut()}>
                  {isGuest ? 'Leave the sample' : 'Log out'}
                </button>
              </li>
            </ul>
            {username && (
              <p className="text-muted">
                Signed in as <strong className="break-all">{username}</strong>
              </p>
            )}
            {isGuest ? (
              // leaving the sample lands on the sign-up form
              <Button variant="strong" className="w-full" onClick={() => void api.logOut()}>
                Sign up
              </Button>
            ) : !deleting ? (
              <Button variant="danger" className="w-full" onClick={() => setDeleting(true)}>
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
          </Sheet>
        )}
      </AnimatePresence>
    </>
  )
}
