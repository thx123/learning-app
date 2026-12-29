import Link from "next/link";
import { findLearner } from "../lib/api";
import { COURSE, COURSES, signInPath, STUDIO } from "../lib/paths";
import { signOut } from "./actions";
import { Day } from "./day";

export async function SiteNav() {
  const learner = await findLearner();
  return (
    <nav className="top" aria-label="Site">
      <span className="links">
        <Link href="/">Learning App</Link>
        <Link href={COURSES}>Courses</Link>
        {learner?.editor && <Link href={STUDIO}>Studio</Link>}
      </span>
      {learner?.guest_until ? (
        // Without "Sign out", because a guest could never come back in.
        <span>
          Demo guest. Your work is kept until <Day at={learner.guest_until} />.
        </span>
      ) : learner ? (
        <form action={signOut}>
          <span>{learner.email}</span>
          <button type="submit">Sign out</button>
        </form>
      ) : (
        !process.env.DEMO_ONLY && <Link href={signInPath(COURSE)}>Sign in</Link>
      )}
    </nav>
  );
}
