"use client";

import { useActionState, useState } from "react";
import type { AccountState } from "./actions";

type Props = {
  action: (state: AccountState, form: FormData) => Promise<AccountState>;
  button: string;
  next: string;
  isNew?: boolean;
};

export function AccountForm({ action, button, next, isNew = false }: Props) {
  const [state, submit, pending] = useActionState(action, {});
  const [shown, setShown] = useState(false);
  return (
    <form className="account" action={submit} onSubmit={() => setShown(false)}>
      <input type="hidden" name="next" value={next} />
      <label>
        Email
        <input name="email" type="email" autoComplete="email" maxLength={254} required defaultValue={state.email} />
      </label>
      <label>
        Password
        <input
          name="password"
          type={shown ? "text" : "password"}
          // While it is shown, the browser must not correct it, or send it to a spelling service.
          spellCheck={false}
          autoCapitalize="none"
          autoCorrect="off"
          autoComplete={isNew ? "new-password" : "current-password"}
          minLength={isNew ? 10 : undefined}
          maxLength={128}
          required
          aria-describedby={isNew ? "password-rule" : undefined}
        />
      </label>
      {isNew && <p id="password-rule">At least 10 characters.</p>}
      <label className="check">
        <input type="checkbox" checked={shown} onChange={(event) => setShown(event.target.checked)} />
        Show password
      </label>
      <p role="alert">{state.problem}</p>
      <button type="submit" disabled={pending}>
        {button}
      </button>
    </form>
  );
}
