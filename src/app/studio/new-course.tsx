"use client";

import { useActionState } from "react";
import { createCourse } from "./actions";

export function NewCourse() {
  const [state, submit, pending] = useActionState(createCourse, {});
  return (
    <form className="fields new-course" action={submit}>
      <label>
        Title of a new course
        <input name="title" maxLength={300} required />
      </label>
      <button type="submit" disabled={pending}>
        Create
      </button>
      <p role="alert">{state.problem}</p>
    </form>
  );
}
