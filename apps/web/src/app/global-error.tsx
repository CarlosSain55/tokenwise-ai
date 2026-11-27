"use client";

/**
 * Last-resort error page if the root layout itself fails. It replaces the whole
 * document, so it brings its own <html>/<body> and inline styles.
 */
export default function GlobalError({ reset }: { reset: () => void }) {
  return (
    <html lang="en">
      <body
        style={{
          margin: 0,
          minHeight: "100vh",
          display: "grid",
          placeItems: "center",
          fontFamily: "Arial, Helvetica, sans-serif",
          background: "#06090d",
          color: "#141719",
        }}
      >
        <div
          role="alert"
          style={{
            background: "#fff",
            borderRadius: 16,
            padding: 32,
            maxWidth: 420,
            margin: 16,
          }}
        >
          <h1 style={{ marginTop: 0 }}>Something went wrong</h1>
          <p>TokenWise could not load. Please try again in a moment.</p>
          <button
            type="button"
            onClick={reset}
            style={{
              padding: "12px 18px",
              borderRadius: 7,
              border: 0,
              background: "#161b1f",
              color: "#fff",
              fontWeight: 700,
              cursor: "pointer",
            }}
          >
            Try again
          </button>
        </div>
      </body>
    </html>
  );
}
