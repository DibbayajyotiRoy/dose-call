import { useEffect, useState } from 'react'

const MESSAGES = ['Reading the prescription…', 'Finding the medicine names…', 'Working out the times…', 'Almost there…']
const EVERY_MS = 1600

export default function ReadingMessage() {
  const [index, setIndex] = useState(0)

  useEffect(() => {
    const timer = window.setInterval(() => setIndex((i) => Math.min(i + 1, MESSAGES.length - 1)), EVERY_MS)
    return () => window.clearInterval(timer)
  }, [])

  return (
    <div className="text-center" role="status">
      <p className="font-medium">{MESSAGES[index]}</p>
      <p className="mt-1 text-[0.875rem] text-muted">This usually takes a few seconds.</p>
    </div>
  )
}
