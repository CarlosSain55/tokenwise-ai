/**
 * Shown only while the page is not interactive yet. It fades in after a few seconds
 * (pure CSS, so it works even if the page's JavaScript never starts) and disappears
 * as soon as the page is ready.
 */
export function NotReadyHint({ ready }: { ready: boolean }) {
  if (ready) return null;
  return (
    <p className="not-ready-hint" role="status">
      Still loading? Refresh the page. If it stays like this, open{" "}
      <a href="http://localhost:3000/optimizer">http://localhost:3000</a> and
      check that <code>npm run dev</code> is running.
    </p>
  );
}
