"use client";

import { emptyChoice, emptyQuestion, removeAt, replaceAt, type EditedLesson, type EditedQuestion } from "../../../lib/draft";

type Props = { lesson: EditedLesson; onChange: (lesson: EditedLesson) => void };

export function LessonFields({ lesson, onChange }: Props) {
  const { title, summary, body, exercises } = lesson;
  return (
    <section className="fields" aria-labelledby="lesson">
      <h2 id="lesson">{title || "New lesson"}</h2>
      <label>
        Lesson title
        <input value={title} maxLength={300} onChange={event => onChange({ ...lesson, title: event.target.value })} />
      </label>
      <label>
        Lesson summary
        <input value={summary} maxLength={300} onChange={event => onChange({ ...lesson, summary: event.target.value })} />
      </label>
      <label>
        Lesson text
        <textarea
          rows={14}
          value={body}
          maxLength={20_000}
          aria-describedby="markdown"
          onChange={event => onChange({ ...lesson, body: event.target.value })}
        />
      </label>
      <p className="hint" id="markdown">
        Markdown: <code>## Heading</code>, <code>**bold**</code>, <code>- list</code>, and tables.
      </p>
      {exercises.map((question, i) => (
        <QuestionFields
          key={question.key}
          number={i + 1}
          question={question}
          onChange={changed => onChange({ ...lesson, exercises: replaceAt(exercises, i, changed) })}
          onRemove={() => onChange({ ...lesson, exercises: removeAt(exercises, i) })}
        />
      ))}
      <button
        type="button"
        className="quiet"
        disabled={exercises.length >= 20}
        onClick={() => onChange({ ...lesson, exercises: [...exercises, emptyQuestion()] })}
      >
        Add a question
      </button>
    </section>
  );
}

type QuestionProps = {
  number: number;
  question: EditedQuestion;
  onChange: (question: EditedQuestion) => void;
  onRemove: () => void;
};

function QuestionFields({ number, question, onChange, onRemove }: QuestionProps) {
  const { key, prompt, choices } = question;
  return (
    <fieldset className="card question">
      <legend>Question {number}</legend>
      <label>
        Question
        <textarea
          rows={2}
          value={prompt}
          maxLength={1_000}
          onChange={event => onChange({ ...question, prompt: event.target.value })}
        />
      </label>
      {choices.map((choice, i) => {
        const change = (fields: Partial<typeof choice>) =>
          onChange({ ...question, choices: replaceAt(choices, i, { ...choice, ...fields }) });
        return (
          // Choices have no id of their own, and their fields hold no state.
          <div className="choice" key={i} role="group" aria-label={`Choice ${i + 1}`}>
            <label className="right">
              <input
                type="radio"
                name={key}
                checked={choice.correct}
                onChange={() =>
                  onChange({ ...question, choices: choices.map((other, j) => ({ ...other, correct: i === j })) })
                }
              />
              Right answer
            </label>
            {choices.length > 2 && (
              <button
                type="button"
                className="quiet"
                aria-label={`Remove choice ${i + 1}`}
                onClick={() => onChange({ ...question, choices: removeAt(choices, i) })}
              >
                ✕
              </button>
            )}
            <label>
              Choice
              <input value={choice.text} maxLength={1_000} onChange={event => change({ text: event.target.value })} />
            </label>
            <label>
              Why it is right or wrong
              <input value={choice.why} maxLength={1_000} onChange={event => change({ why: event.target.value })} />
            </label>
          </div>
        );
      })}
      <div className="row">
        <button
          type="button"
          className="quiet"
          disabled={choices.length >= 6}
          onClick={() => onChange({ ...question, choices: [...choices, emptyChoice()] })}
        >
          Add a choice
        </button>
        <button type="button" className="quiet" onClick={() => confirm("Remove this question?") && onRemove()}>
          Remove the question
        </button>
      </div>
    </fieldset>
  );
}
