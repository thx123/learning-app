import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { api, ApiError, findLearner, type Schemas } from "../../../lib/api";
import { STUDIO } from "../../../lib/paths";
import { Start } from "./start";

export const metadata: Metadata = {
  title: "Try the course studio",
  robots: { index: false, follow: false }, // Whoever has the address can come in.
  referrer: "no-referrer",
};

async function readLink(code: string) {
  try {
    return await api<Schemas["DemoOut"]>(`/demo/${encodeURIComponent(code)}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
}

export default async function TryPage({ params }: PageProps<"/try/[code]">) {
  const { code } = await params;
  const [link, learner] = await Promise.all([readLink(code), findLearner()]);
  return (
    <main>
      <header>
        <h1>Try the course studio</h1>
        <p>Turn what an expert knows into a lesson that people can practice with. There is no account to create.</p>
      </header>
      <ol className="lessons">
        <li>Open a short course on using open source at work, and change anything in it.</li>
        <li>Let AI draft a second lesson from an expert&apos;s notes. Every sentence shows its source.</li>
        <li>Review what changed, publish it, and take the lesson as a learner.</li>
      </ol>
      {learner?.guest_until ? (
        <>
          <p>
            <Link className="next" href={STUDIO}>
              Go on where you were
            </Link>
          </p>
          {link.is_open && (
            <>
              <Start code={code} again />
              <p className="hint">If you start over, you can&apos;t go back to what you made before.</p>
            </>
          )}
        </>
      ) : link.is_open ? (
        <>
          <Start code={code} />
          <p className="hint">
            Only you can see what you make. It is deleted after {link.days} days, so don&apos;t put anything private in it.
            {learner && ` You will be signed out of ${learner.email}.`}
          </p>
        </>
      ) : (
        <p>This link has ended. Ask the person who sent it for a new one.</p>
      )}
    </main>
  );
}
