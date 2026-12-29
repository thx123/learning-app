"use client";

import { useActionState } from "react";
import { startDemo } from "../../actions";

export function Start({ code }: { code: string }) {
  const [state, submit, pending] = useActionState(startDemo.bind(null, code), {});
  return (
    <form action={submit}>
      <button type="submit" disabled={pending}>
        Start
      </button>
      <p role="alert">{state.problem}</p>
    </form>
  );
}
