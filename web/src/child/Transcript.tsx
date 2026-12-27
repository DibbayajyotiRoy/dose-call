import type { TranscriptLine } from '../api'

export default function Transcript({ lines, name }: { lines: TranscriptLine[]; name: string }) {
  return (
    <section aria-label="What was said" className="border-t border-line pt-4">
      <h3 className="mb-2 text-lg font-bold">What was said</h3>
      {lines.length === 0 ? (
        <p className="text-muted">Nobody spoke on this call.</p>
      ) : (
        <ol className="space-y-3">
          {lines.map((line, index) => (
            <li key={index} className={line.role === 'parent' ? 'ml-6 border-l-4 border-ink pl-3' : 'mr-6 text-muted'}>
              <span className="block text-[0.9375rem] font-bold">{line.role === 'parent' ? name : 'Dose Call'}</span>
              <p className="leading-relaxed wrap-break-word">{line.text || <em>(said nothing)</em>}</p>
              {line.role === 'parent' && line.en && (
                <p className="text-[0.9375rem] text-muted text-pretty">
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
