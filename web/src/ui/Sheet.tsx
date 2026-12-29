import { X } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useId, useRef, type ReactNode } from 'react'

interface Props {
  title: string
  onClose: () => void
  children: ReactNode
}

/** A bottom sheet on phones, a centred dialog on wider screens. Wrap in <AnimatePresence>. */
export default function Sheet({ title, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const reduced = useReducedMotion()
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      dialog?.close()
      document.body.style.overflow = ''
    }
  }, [])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className="fixed inset-0 m-0 flex h-full max-h-none w-full max-w-none items-end justify-center overflow-clip border-0 bg-transparent p-0 text-ink backdrop:bg-transparent sm:items-center sm:p-6"
    >
      <motion.div
        aria-hidden
        className="absolute inset-0 bg-ink/35"
        onClick={onClose}
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: 0.15 }}
      />
      <motion.div
        className="relative flex max-h-[88dvh] w-full max-w-lg flex-col rounded-t-2xl bg-white shadow-sheet sm:rounded-2xl"
        initial={reduced ? { opacity: 0 } : { y: '100%' }}
        animate={reduced ? { opacity: 1 } : { y: 0 }}
        exit={reduced ? { opacity: 0 } : { y: '100%', transition: { duration: 0.14 } }}
        transition={{ type: 'spring', bounce: 0, duration: 0.24 }}
      >
        <header className="mx-5 mb-4 flex items-center justify-between gap-3 pt-3">
          <h2 id={titleId} className="text-lg font-semibold leading-tight text-balance">
            {title}
          </h2>
          <button type="button" autoFocus onClick={onClose} aria-label="Close" className="grid size-12 shrink-0 cursor-pointer place-items-center rounded-[10px] -mr-3 hover:bg-foil">
            <X size={22} aria-hidden />
          </button>
        </header>
        <div className="space-y-5 overflow-y-auto px-5 pb-[calc(1.5rem+env(safe-area-inset-bottom))]">{children}</div>
      </motion.div>
    </dialog>
  )
}
