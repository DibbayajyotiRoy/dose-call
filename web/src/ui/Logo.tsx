/** The mark: one capsule, half ink and half marigold. Also in public/favicon.svg. */
export default function Logo({ className }: { className: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={`shrink-0 ${className}`}>
      <g transform="rotate(-45 16 16)">
        <path d="M16 9H9a7 7 0 0 0 0 14h7Z" fill="#14161a" />
        <path d="M16 9h7a7 7 0 0 1 0 14h-7Z" fill="#ffb800" />
        <rect x="2" y="9" width="28" height="14" rx="7" fill="none" stroke="#14161a" strokeWidth="2" />
      </g>
    </svg>
  )
}
