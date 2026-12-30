"use client";

import { useActionState } from "react";
import { startDemo } from "../../actions";

export function Start({ code, again }: { code: string; again?: boolean }) {
  const [state, submit, pending] = useActionState(startDemo.bind(null, code), {});
  return (
    <form action={submit}>
      <button type="submit" className={again ? "quiet" : undefined} disabled={pending}>
        {again ? "Start over with a new course" : "Start"}
      </button>
      <p role="alert">{state.problem}</p>
    </form>
  );
}
