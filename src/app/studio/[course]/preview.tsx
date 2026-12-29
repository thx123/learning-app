"use client";

import { useDeferredValue } from "react";
import { isComplete, type EditedLesson } from "../../../lib/draft";
import { LessonBody } from "../../courses/lesson-body";
import { Quiz } from "../../courses/quiz";

// The lesson as learners will see it. Answers are checked here and never saved.
export function Preview({ lesson }: { lesson: EditedLesson }) {
  const { title, body, exercises } = useDeferredValue(lesson); // Typing stays quick in a long lesson.
  return (
    <section className="preview card" aria-labelledby="preview">
      <h2 id="preview">Preview</h2>
      <h3>{title || "New lesson"}</h3>
      <LessonBody text={body} />
      {exercises.map(question =>
        isComplete(question) ? (
          <Quiz
            key={JSON.stringify(question)} // An edited question starts again.
            exercise={{
              id: `preview-${question.key}`,
              prompt: question.prompt,
              choices: question.choices.map(choice => choice.text),
              solved: false,
            }}
            grade={text => {
              const choice = question.choices.find(choice => choice.text === text);
              return { correct: !!choice?.correct, why: choice?.why ?? "" };
            }}
          />
        ) : (
          <p className="hint" key={question.key}>
            This question isn&apos;t finished yet.
          </p>
        ),
      )}
    </section>
  );
}
