const WIDTHS = ["w-11/12", "w-4/5", "w-3/4", "w-5/6", "w-2/3", "w-9/12"];

interface SkeletonProps {
  /** What is loading, as a screen reader should hear it ("Loading the run…"). */
  label: string;
  /** Stat tiles across the top (0 for none). */
  stats?: number;
  /** A chart or editor block under them, and its height in pixels. */
  block?: boolean;
  height?: number;
  /** Lines of a list or table. */
  rows?: number;
  /** Inside a panel without its own padding. */
  padded?: boolean;
}

/** A placeholder in the shape of what is loading (stat tiles, a chart, a list), so the page
 *  keeps its layout instead of a line of text jumping to a full page. Screen readers hear the
 *  label once (a polite status); the pulse stops for people who ask for less motion. */
export function Skeleton({ label, stats = 4, block = true, height = 192, rows = 0, padded = false }: SkeletonProps) {
  return (
    <div role="status" aria-live="polite" className={`flex flex-col gap-4 ${padded ? "px-4 py-5" : ""}`}>
      <span className="sr-only">{label}</span>
      <div aria-hidden="true" className="flex flex-col gap-4 motion-safe:animate-pulse">
        {stats > 0 && (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {Array.from({ length: stats }, (_, i) => (
              <div key={i} className="flex flex-col gap-2">
                <div className="h-3 w-20 rounded bg-line" />
                <div className="h-6 w-28 rounded bg-line" />
              </div>
            ))}
          </div>
        )}
        {block && <div className="rounded-lg bg-line" style={{ height }} />}
        {rows > 0 && (
          <div className="flex flex-col gap-3">
            {Array.from({ length: rows }, (_, i) => (
              <div key={i} className={`h-3.5 rounded bg-line ${WIDTHS[i % WIDTHS.length]}`} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/** A list or table loading: lines only. */
export function SkeletonRows({ label, rows = 6, padded = false }: { label: string; rows?: number; padded?: boolean }) {
  return <Skeleton label={label} stats={0} block={false} rows={rows} padded={padded} />;
}
