/** A placeholder in the shape of what is loading: a row of stat tiles over a block, so the page
 *  keeps its layout instead of a line of text jumping to a full page. Screen readers hear the
 *  label once (a polite status); the pulse stops for people who ask for less motion. */
export function Skeleton({ label, stats = 4, block = true }: { label: string; stats?: number; block?: boolean }) {
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-4">
      <span className="sr-only">{label}</span>
      <div aria-hidden="true" className="flex flex-col gap-4 motion-safe:animate-pulse">
        {stats > 0 && (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {Array.from({ length: stats }, (_, i) => (
              <div key={i} className="flex flex-col gap-2">
                <div className="h-3 w-20 rounded bg-raised" />
                <div className="h-6 w-28 rounded bg-raised" />
              </div>
            ))}
          </div>
        )}
        {block && <div className="h-48 rounded-lg bg-raised" />}
      </div>
    </div>
  );
}
