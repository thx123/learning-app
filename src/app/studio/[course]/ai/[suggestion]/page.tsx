import type { Metadata } from "next";
import Link from "next/link";
import type { Schemas } from "../../../../../lib/api";
import { aiPath, draftPath } from "../../../../../lib/paths";
import { readSuggestion } from "../../../../../lib/studio";
import { isWorking, suggestionStates } from "../../../states";
import { Refresher } from "../../refresher";
import { AskAgain, Discard } from "./ask-again";
import { KeepForm } from "./keep-form";

export const metadata: Metadata = { title: "A lesson from AI" };

// Temporal has no sign-in, so only `make dev` says where it is. A deployed copy shows no link.
function WorkflowLink({ id, state }: { id: string; state: Schemas["SuggestionOut"]["state"] }) {
  const temporal = process.env.TEMPORAL_UI;
  if (!temporal || state === "waiting") return null; // It may not have started yet.
  return (
    <p>
      {state === "ready"
        ? "Behind this page, a workflow is waiting for your decision."
        : "Behind this page, a workflow runs these steps."}{" "}
      <a href={`${temporal}/namespaces/default/workflows/${encodeURIComponent(`draft/${id}`)}`} target="_blank" rel="noreferrer">
        See it in Temporal
      </a>
    </p>
  );
}

export default async function SuggestionPage({ params }: PageProps<"/studio/[course]/ai/[suggestion]">) {
  const { course, suggestion: id } = await params;
  const suggestion = await readSuggestion(course, id);
  const { state, round, lesson, steps, problem, note, source, audience, prepared } = suggestion;
  return (
    <main className="narrow">
      <p>
        <Link href={draftPath(course)}>Back to {suggestion.course_title || "the draft"}</Link>
      </p>
      <header>
        <h1>{lesson?.title ?? "A lesson from AI"}</h1>
        <p>{lesson?.summary ?? `For: ${audience}`}</p>
      </header>
      <section className="card" aria-labelledby="state">
        <div role="status">
          <h2 id="state">{suggestionStates[state]}</h2>
        </div>
        {prepared && (
          <p className="hint">
            What AI wrote, and what it found when it checked, was prepared in advance. The app&apos;s own checks are real.
          </p>
        )}
        {steps.length > 0 && (
          <ol className="steps" aria-label="What happened">
            {steps.map(step => (
              <li key={step.at}>
                {step.text}
                {step.found.length > 0 && (
                  <details>
                    <summary>What it found</summary>
                    <ul>
                      {step.found.map(({ text, reason }, i) => (
                        <li key={i}>
                          “{text}” <span className="hint">{reason}</span>
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </li>
            ))}
          </ol>
        )}
        {note && <p>You asked for: “{note}”</p>}
        {problem && <p role="alert">{problem}</p>}
        {isWorking(state) && (
          <>
            <p>You can leave this page. The work goes on, and the course&apos;s page shows when it is ready.</p>
            <Refresher />
          </>
        )}
        <WorkflowLink id={id} state={state} />
        {state === "discarded" && (
          <p>
            <Link href={aiPath(course)}>Draft another lesson</Link>
          </p>
        )}
      </section>
      {state === "ready" && lesson && <KeepForm key={round} course={course} id={id} round={round} lesson={lesson} />}
      {suggestion.can_ask && (
        <AskAgain key={`${round} ${state}`} course={course} id={id} round={round} notes={suggestion.notes} failed={state === "failed"} />
      )}
      {(isWorking(state) || state === "ready" || state === "failed") && <Discard course={course} id={id} round={round} />}
      <details className="card">
        <summary>The source</summary>
        <p className="source">{source}</p>
      </details>
    </main>
  );
}
