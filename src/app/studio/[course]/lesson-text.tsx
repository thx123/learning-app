"use client";

import { useRef } from "react";
import { format, type Format } from "../../../lib/format";

const buttons: [Format, string][] = [
  ["heading", "Heading"],
  ["bold", "Bold"],
  ["list", "List"],
  ["table", "Table"],
];

// A lesson's Markdown, with buttons for those who don't know it.
export function LessonText({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const field = useRef<HTMLTextAreaElement>(null);

  function apply(kind: Format) {
    const area = field.current!;
    const { from, to, insert, select } = format(kind, area.value, area.selectionStart, area.selectionEnd);
    area.focus();
    if (area.value.length - (to - from) + insert.length > area.maxLength) return; // Would be cut off.
    area.setSelectionRange(from, to);
    // Old, but the only way to change a field so that Undo still works. It counts as typing, so
    // onChange below hears about it.
    document.execCommand(insert ? "insertText" : "delete", false, insert);
    area.setSelectionRange(...select);
  }

  return (
    <div className="lesson-text">
      <label htmlFor="lesson-text">Lesson text</label>
      <div className="row" role="group" aria-label="Formatting">
        {buttons.map(([kind, name]) => (
          <button key={kind} type="button" className="quiet" onClick={() => apply(kind)}>
            {name}
          </button>
        ))}
      </div>
      <textarea
        id="lesson-text"
        ref={field}
        rows={14}
        value={value}
        maxLength={20_000}
        aria-describedby="formatting"
        onChange={event => onChange(event.target.value)}
        onKeyDown={event => {
          if (event.key.toLowerCase() !== "b" || !(event.metaKey || event.ctrlKey) || event.shiftKey || event.altKey) return;
          event.preventDefault();
          apply("bold");
        }}
      />
      <p className="hint" id="formatting">
        Select text, then choose a button. The preview shows what learners will see. You can also type Markdown.
      </p>
    </div>
  );
}
