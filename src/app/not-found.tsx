import type { Metadata } from "next";
import Link from "next/link";
import { COURSES } from "../lib/paths";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main>
      <header>
        <h1>This page doesn&apos;t exist</h1>
        <p>The address may be mistyped, or the page may be gone.</p>
      </header>
      <p>
        <Link className="next" href="/">
          Go to the home page
        </Link>
      </p>
      <p>
        <Link href={COURSES} prefetch={false}>
          All courses
        </Link>
      </p>
    </main>
  );
}
