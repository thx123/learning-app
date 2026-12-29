"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import type { components } from "../../../../lib/api-types";
import { suggestLesson } from "../../actions";
import { FAILED } from "../../states";

type Props = { course: string; ai: components["schemas"]["AiInfo"] };

export function SourceForm({ course, ai: { live, samples } }: Props) {
  const example = samples[0];
  const [id] = useState(() => crypto.randomUUID()); // The same if the form is sent again.
  const [source, setSource] = useState(live ? "" : (example?.source ?? ""));
  const [audience, setAudience] = useState(live ? "" : (example?.audience ?? ""));
  const router = useRouter();
  const [problem, setProblem] = useState("");
  const [pending, startTransition] = useTransition();
  return (
    <form
      className="fields"
      onSubmit={event => {
        event.preventDefault();
        startTransition(async () => {
          const reply = await suggestLesson(course, { id, source, audience }).catch(() => FAILED);
          if ("next" in reply) router.push(reply.next);
          else setProblem(reply.problem);
        });
      }}
    >
      {live ? (
        <>
          <p>The source is sent to Google&apos;s Gemini. Only use text that you may share with it.</p>
          {example && (
            <button
              type="button"
              className="quiet"
              onClick={() => {
                setSource(example.source);
                setAudience(example.audience);
              }}
            >
              Use an example
            </button>
          )}
        </>
      ) : (
        <p className="card prepared">
          This copy of the app isn&apos;t connected to an AI service, so it only works with this example. What AI writes,
          and what it finds when it checks, was prepared in advance. The app&apos;s own checks are real.
        </p>
      )}
      <label>
        Who is it for?
        <input
          value={audience}
          maxLength={300}
          required
          readOnly={!live}
          onChange={event => setAudience(event.target.value)}
        />
      </label>
      <label>
        <span>Source {!live && <span className="hint">(scroll to read it all)</span>}</span>
        <textarea
          rows={live ? 16 : 4} // The example can't be changed, so it leaves room for the button.
          value={source}
          minLength={200}
          maxLength={20_000}
          required
          readOnly={!live}
          onChange={event => setSource(event.target.value)}
        />
      </label>
      <button type="submit" disabled={pending}>
        Draft a lesson
      </button>
      <p role="alert">{problem}</p>
    </form>
  );
}
