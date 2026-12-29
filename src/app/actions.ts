"use server";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { api, ApiError, SESSION, type Schemas } from "../lib/api";
import { COURSE, draftPath, reviewPath, safeNext, signInPath } from "../lib/paths";

export type AccountState = { email?: string; problem?: string };

async function keepSignIn({ token, expires_at }: Schemas["Token"]) {
  (await cookies()).set(SESSION, token, {
    expires: new Date(expires_at),
    httpOnly: true,
    sameSite: "lax",
    secure: (await headers()).get("x-forwarded-proto") === "https",
  });
}

async function openAccount(path: "/sign-in" | "/sign-up", form: FormData): Promise<AccountState> {
  const email = String(form.get("email") ?? "");
  try {
    await keepSignIn(await api<Schemas["Token"]>(path, { email, password: String(form.get("password") ?? "") }));
  } catch (error) {
    return { email, problem: explain(error) };
  }
  redirect(safeNext(form.get("next")));
}

function explain(error: unknown): string {
  if (!(error instanceof ApiError)) return "That didn't work. Try again in a moment.";
  if (error.status === 422) return "Enter a valid email, and a password of 10 to 128 characters.";
  return error.message;
}

export async function signIn(_: AccountState, form: FormData) {
  return openAccount("/sign-in", form);
}

export async function signUp(_: AccountState, form: FormData) {
  return openAccount("/sign-up", form);
}

export async function startDemo(code: string): Promise<{ problem?: string }> {
  let started: Schemas["Started"];
  try {
    started = await api<Schemas["Started"]>(`/demo/${encodeURIComponent(code)}/start`, {});
  } catch (error) {
    return { problem: error instanceof ApiError ? error.message : "That didn't work. Try again in a moment." };
  }
  await keepSignIn(started.token);
  redirect(draftPath(started.course_id));
}

export async function skipToReview(course: string): Promise<{ problem?: string }> {
  try {
    await api(`/courses/${encodeURIComponent(course)}/skip`, {});
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return { problem: "Your demo has ended." };
    return { problem: error instanceof ApiError ? error.message : "That didn't work. Try again in a moment." };
  }
  redirect(reviewPath(course));
}

export async function signOut() {
  try {
    await api("/sign-out", {});
  } catch (error) {
    console.error("The API could not end the sign-in", error); // Still forget it in this browser.
  }
  (await cookies()).delete(SESSION);
  redirect(COURSE);
}

export async function answer(
  exercise: string,
  attempt: Schemas["Answer"],
  page: string,
): Promise<Schemas["Result"] | { problem: string }> {
  try {
    return await api<Schemas["Result"]>(`/exercises/${encodeURIComponent(exercise)}/attempts`, attempt);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) redirect(signInPath(safeNext(page)));
    if (error instanceof ApiError && error.status === 403) {
      return { problem: "Someone else is signed in now. Reload the page before you answer." };
    }
    if (error instanceof ApiError && [404, 409].includes(error.status)) {
      return { problem: "This exercise has changed or was removed. Reload the page." };
    }
    return { problem: "Your answer may not have been saved. Try again in a moment." };
  }
}
