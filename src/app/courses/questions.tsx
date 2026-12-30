"use client";

import { useState, type ReactNode } from "react";
import type { components } from "../../lib/api-types";
import { Quiz } from "./quiz";

type Props = {
  exercises: components["schemas"]["ExerciseOut"][];
  page: string;
  learner?: string;
  children: ReactNode; // The link to what comes next.
};

// A lesson's questions, and congratulations for whoever solves the last one.
export function Questions({ exercises, page, learner, children }: Props) {
  const [before] = useState(() => exercises.filter(exercise => exercise.solved).map(exercise => exercise.id));
  const [now, setNow] = useState<string[]>([]);
  // Not for someone who solved them all on an earlier visit.
  const missing = exercises.filter(({ id }) => !before.includes(id));
  const finished = missing.length > 0 && missing.every(({ id }) => now.includes(id));
  return (
    <>
      {exercises.map(exercise => (
        <Quiz
          key={exercise.id}
          exercise={exercise}
          page={page}
          learner={learner}
          onSolved={() => setNow(ids => [...ids, exercise.id])}
        />
      ))}
      <div className={finished ? "card finished" : undefined}>
        {/* Always there, so that a screen reader says what appears in it. */}
        <div role="status">
          {finished && (
            <>
              <h3>Congratulations!</h3>
              <p>You solved every question in this lesson.</p>
            </>
          )}
        </div>
        {children}
      </div>
    </>
  );
}
