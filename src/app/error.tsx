"use client";

export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <main>
      <h1>This page can&apos;t load right now</h1>
      <p>Your saved answers are safe. Try again in a moment.</p>
      <button type="button" onClick={() => retry()}>
        Try again
      </button>
    </main>
  );
}
