import type { TranscriptLine } from '../api'

export default function Transcript({ lines, name }: { lines: TranscriptLine[]; name: string }) {
  return (
    <section aria-label="What was said">
      <h3 className="mb-2 font-bold">What was said</h3>
      {lines.length === 0 ? (
        <p className="text-muted">Nobody spoke on this call.</p>
      ) : (
        <ol className="space-y-2">
          {lines.map((line, index) => (
            <li key={index} className={`flex flex-col ${line.role === 'parent' ? 'items-end' : 'items-start'}`}>
              <span className="px-1 text-xs font-semibold text-muted">{line.role === 'parent' ? name : 'Dose Call'}</span>
              <p className={`max-w-[85%] rounded-2xl px-4 py-2.5 leading-relaxed ${line.role === 'parent' ? 'bg-brand-soft' : 'bg-surface ring-1 ring-line'}`}>
                {line.text || <em className="text-muted">(said nothing)</em>}
              </p>
              {line.role === 'parent' && line.en && (
                <p className="max-w-[85%] px-1 pt-1 text-right text-sm text-muted text-pretty">
                  <span className="font-semibold">English (automatic):</span> {line.en}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
