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

const workflowDoes: Record<Schemas["SuggestionOut"]["state"], string> = {
  waiting: "runs the writing and the checks",
  working: "runs the writing and the checks",
  ready: "is waiting for your decision",
  failed: "is waiting for you",
  added: "ran these steps",
  discarded: "ran these steps",
};

// Temporal has no sign-in, so only `make dev` says where it is. A deployed copy shows nothing.
function WorkflowLine({ id, state, started }: { id: string; state: Schemas["SuggestionOut"]["state"]; started: boolean }) {
  const temporal = process.env.TEMPORAL_UI;
  if (!temporal || (!started && !isWorking(state))) return null;
  return (
    <p className="workflow">
      A Temporal workflow {workflowDoes[state]}.
      {started && (
        <a href={`${temporal}/namespaces/default/workflows/${encodeURIComponent(`draft/${id}`)}`} target="_blank" rel="noreferrer">
          See it in Temporal
        </a>
      )}
    </p>
  );
}

// The first thing for the editor to check: what the AI wrote without a passage to show for it.
function Unsourced({ lesson }: { lesson: Schemas["SuggestedLesson"] }) {
  const found = lesson.blocks
    .filter(block => block.kind !== "heading")
    .flatMap(block => block.sentences)
    .filter(sentence => !sentence.quote);
  if (!found.length) return null;
  const one = found.length === 1;
  return (
    <p className="card warning">
      {one ? "1 sentence isn't" : `${found.length} sentences aren't`} in the source. Check {one ? "it" : "them"} before
      you add the lesson. <a href={`#sentence-${found[0]!.number}`}>{one ? "Go to the sentence" : "Go to the first one"}</a>
    </p>
  );
}

export default async function SuggestionPage({ params }: PageProps<"/studio/[course]/ai/[suggestion]">) {
  const { course, suggestion: id } = await params;
  const suggestion = await readSuggestion(course, id);
  const { state, round, lesson, steps, problem, note, source, audience, prepared } = suggestion;
  // Until a first step, or the end of a first round, there may be no workflow to open.
  const started = steps.length > 0 || round > 1 || state === "failed";
  return (
    <main className="narrow">
      <p>
        <Link href={draftPath(course)}>Back to {suggestion.course_title || "the draft"}</Link>
      </p>
      <header>
        <h1>{lesson?.title ?? "A lesson from AI"}</h1>
        <p>{lesson?.summary ?? `For: ${audience}`}</p>
      </header>
      {state === "ready" && lesson && <Unsourced lesson={lesson} />}
      <section className="card" aria-labelledby="state">
        <div role="status">
          <h2 id="state">{suggestionStates[state]}</h2>
        </div>
        <WorkflowLine id={id} state={state} started={started} />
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
            <p className="leave">You can leave this page. The work goes on, and the course&apos;s page shows when it is ready.</p>
            <Refresher />
          </>
        )}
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
