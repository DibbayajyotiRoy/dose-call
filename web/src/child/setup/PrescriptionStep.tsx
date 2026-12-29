import { AnimatePresence } from 'motion/react'
import { useEffect, useRef, useState } from 'react'

import { api, type Medicine } from '../../api'
import Camera from './Camera'
import PhotoChoices from './PhotoChoices'
import ReadingState from './ReadingState'
import StepHeading from './StepHeading'
import { smooth } from '../../ui/smooth'

interface Props {
  onRead: (medicines: Medicine[]) => void
  onByHand: () => void
}

interface Chosen {
  file: Blob
  name: string
  preview: string | null // object URL; null for PDFs
}

export default function PrescriptionStep({ onRead, onByHand }: Props) {
  const [chosen, setChosen] = useState<Chosen | null>(null)
  const [error, setError] = useState('')
  const [camera, setCamera] = useState(false)
  const attempt = useRef(0) // a newer photo, or leaving the step, makes older answers stale

  useEffect(
    () => () => {
      attempt.current += 1
    },
    [],
  )
  useEffect(
    () => () => {
      if (chosen?.preview) URL.revokeObjectURL(chosen.preview)
    },
    [chosen?.preview],
  )

  async function send(file: Blob, name: string) {
    const mine = (attempt.current += 1)
    setError('')
    try {
      const { medicines } = await api.readPrescription(file, name)
      if (mine !== attempt.current) return
      if (medicines.length === 0) setError('We could not find any medicines in that. Try a sharper, well-lit photo of the whole page.')
      else onRead(medicines)
    } catch (failure) {
      if (mine === attempt.current) setError((failure as Error).message)
    }
  }

  function choose(file: Blob, name: string) {
    const preview = file.type === 'application/pdf' ? null : URL.createObjectURL(file)
    smooth(() => {
      setCamera(false)
      setChosen({ file, name, preview })
    })
    send(file, name)
  }

  async function sample() {
    try {
      const response = await fetch('/sample-prescription.png')
      if (!response.ok) throw new Error()
      choose(await response.blob(), 'sample-prescription.png')
    } catch {
      setError('Could not load the sample prescription. Please try again.')
    }
  }

  function startOver() {
    attempt.current += 1
    smooth(() => {
      setChosen(null)
      setError('')
    })
  }

  if (chosen) {
    return <ReadingState preview={chosen.preview} name={chosen.name} error={error} onRetry={() => send(chosen.file, chosen.name)} onStartOver={startOver} />
  }

  return (
    <div className="min-h-0 space-y-5 overflow-y-auto p-4 sm:px-6 sm:py-5">
      <StepHeading title="Add the prescription" text="One clear photo is enough. We'll read the medicines and times, and you check them." />
      <PhotoChoices error={error} onFile={choose} onCamera={() => setCamera(true)} onSample={sample} onByHand={onByHand} />
      <AnimatePresence>{camera && <Camera onPhoto={(photo) => choose(photo, 'prescription.jpg')} onClose={() => setCamera(false)} />}</AnimatePresence>
    </div>
  )
}
