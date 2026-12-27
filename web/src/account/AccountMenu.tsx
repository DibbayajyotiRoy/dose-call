import { Bot, UserRound } from 'lucide-react'
import { AnimatePresence } from 'motion/react'
import { useEffect, useState, type FormEvent } from 'react'

import { api } from '../api'
import Button from '../ui/Button'
import Field from '../ui/Field'
import Sheet from '../ui/Sheet'

/** Who is signed in; log out, or delete the account. */
export default function AccountMenu() {
  const [username, setUsername] = useState('')
  const [open, setOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.me().then((me) => setUsername(me.username), () => {})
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
      <Button variant="quiet" className="min-w-0" aria-haspopup="dialog" onClick={() => setOpen(true)}>
        <UserRound size={20} className="shrink-0" aria-hidden />
        <span className="truncate">{username || 'Account'}</span>
      </Button>
      <AnimatePresence>
        {open && (
          <Sheet title="Your account" onClose={close}>
            {username && (
              <p>
                Signed in as <strong className="break-all">{username}</strong>
              </p>
            )}
            <a href="/connect" className="flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-brand-soft px-5 py-3 text-center font-semibold text-brand-strong">
              <Bot size={20} aria-hidden />
              Connect your AI agent
            </a>
            <Button variant="secondary" className="w-full" onClick={() => void api.logOut()}>
              Log out
            </Button>
            {!deleting ? (
              <Button variant="danger" className="w-full" onClick={() => setDeleting(true)}>
                Delete my account
              </Button>
            ) : (
              <form onSubmit={remove} noValidate className="space-y-4">
                <p className="text-pretty">This deletes your account, your parent's details, the medicines and all calls. It cannot be undone.</p>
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
