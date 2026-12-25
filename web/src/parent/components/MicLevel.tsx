import { motion, useReducedMotion, useSpring, useTransform, type MotionValue } from 'motion/react'

const BARS = [0.45, 0.7, 0.9, 1, 0.9, 0.7, 0.45]

function Bar({ level, weight }: { level: MotionValue<number>; weight: number }) {
  const scale = useTransform(level, (value) => 0.14 + Math.min(1, Math.sqrt(value) * weight) * 0.86)
  return <motion.span style={{ scaleY: scale }} className="h-full w-2 rounded-full bg-call-answer" />
}

/** Bars that move with the parent's voice, so they can see the phone hears them. */
export default function MicLevel({ level }: { level: MotionValue<number> }) {
  const smooth = useSpring(level, { stiffness: 600, damping: 40 })
  const still = useReducedMotion()
  return (
    <div aria-hidden className="flex h-12 [@media(max-height:700px)]:h-8 items-center justify-center gap-2">
      {BARS.map((weight, i) => (
        <Bar key={i} level={still ? level : smooth} weight={weight} />
      ))}
    </div>
  )
}
