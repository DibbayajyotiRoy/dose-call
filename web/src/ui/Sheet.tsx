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
  // a phone slides it up from the edge; a dialog in the middle only needs to settle
  const away = reduced ? { opacity: 0 } : matchMedia('(min-width: 40rem)').matches ? { opacity: 0, y: 8 } : { opacity: 1, y: '100%' }

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      dialog?.close()
      // one sheet can open as another leaves: the last one out unlocks the page
      if (!document.querySelector('dialog[open]')) document.body.style.overflow = ''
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
        className="relative flex max-h-[88dvh] w-full flex-col rounded-t-[20px] bg-white shadow-sheet sm:max-h-[min(40rem,100%)] sm:max-w-md sm:rounded-[20px]"
        initial={away}
        animate={{ opacity: 1, y: 0 }}
        exit={{ ...away, transition: { duration: 0.13 } }}
        transition={{ duration: 0.18, ease: [0.2, 0.8, 0.2, 1] }}
      >
        <span aria-hidden className="mx-auto mt-2 h-1 w-9 shrink-0 rounded-full bg-line sm:hidden" />
        <header className="flex items-center justify-between gap-3 pt-1 pr-3 pb-2 pl-5 sm:pt-3">
          <h2 id={titleId} className="text-lg font-semibold leading-tight text-balance">
            {title}
          </h2>
          <button type="button" autoFocus onClick={onClose} aria-label="Close" className="group grid size-11 shrink-0 cursor-pointer place-items-center rounded-full">
            <span className="grid size-8 place-items-center rounded-full bg-foil text-muted group-hover:bg-line group-hover:text-ink">
              <X size={18} aria-hidden />
            </span>
          </button>
        </header>
        <div className="space-y-4 overflow-y-auto overscroll-contain px-5 pt-1 pb-[calc(1.5rem+env(safe-area-inset-bottom))]">{children}</div>
      </motion.div>
    </dialog>
  )
}
