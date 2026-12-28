import Link from "next/link";
import type { ReactNode } from "react";
import { findLearner } from "../../lib/api";
import { COURSE, signInPath } from "../../lib/paths";
import { signOut } from "../actions";

export default async function CoursesLayout({ children }: { children: ReactNode }) {
  const learner = await findLearner();
  return (
    <>
      <nav className="top" aria-label="Site">
        <Link href="/">Learning App</Link>
        {learner ? (
          <form action={signOut}>
            <span>{learner.email}</span>
            <button type="submit">Sign out</button>
          </form>
        ) : (
          <Link href={signInPath(COURSE)}>Sign in</Link>
        )}
      </nav>
      {children}
    </>
  );
}
