import { FileText } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'

import Banner from '../../ui/Banner'
import Button from '../../ui/Button'
import ReadingMessage from './ReadingMessage'

interface Props {
  preview: string | null
  name: string
  error: string
  onRetry: () => void
  onStartOver: () => void
}

/** The chosen prescription while it is being read, or what went wrong. */
export default function ReadingState({ preview, name, error, onRetry, onStartOver }: Props) {
  const reduced = useReducedMotion()
  return (
    <div className="space-y-5">
      <div className="relative overflow-hidden rounded-3xl bg-surface ring-1 ring-line">
        {preview ? (
          <img src={preview} alt="Your prescription" className="mx-auto max-h-[46dvh] w-full object-contain" />
        ) : (
          <div className="flex h-56 flex-col items-center justify-center gap-2 px-4 text-muted">
            <FileText size={48} aria-hidden />
            <span className="max-w-full truncate font-medium">{name}</span>
          </div>
        )}
        {!error && !reduced && (
          <motion.div
            aria-hidden
            className="pointer-events-none absolute inset-x-0 h-20 border-b-2 border-brand bg-gradient-to-b from-transparent to-brand/20"
            initial={{ top: '-20%' }}
            animate={{ top: '100%' }}
            transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut', repeatType: 'reverse' }}
          />
        )}
      </div>
      {error ? (
        <>
          <Banner>{error}</Banner>
          <div className="grid gap-3">
            <Button onClick={onRetry}>Try again</Button>
            <Button variant="secondary" onClick={onStartOver}>
              Choose another photo
            </Button>
          </div>
        </>
      ) : (
        <>
          <ReadingMessage />
          <Button variant="quiet" className="w-full text-muted" onClick={onStartOver}>
            Cancel
          </Button>
        </>
      )}
    </div>
  )
}
