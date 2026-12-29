import Link from "next/link";
import { COURSES } from "../lib/paths";

// A public demo has only guests, who come with a link.
export function NoAccounts() {
  return (
    <main>
      <h1>You need a link to try this</h1>
      <p>This copy of the app has no accounts. If you got a link to try it, open that link again.</p>
      <p>
        <Link href={COURSES}>See the courses</Link>
      </p>
    </main>
  );
}
