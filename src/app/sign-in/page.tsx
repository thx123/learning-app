import type { Metadata } from "next";
import Link from "next/link";
import { safeNext } from "../../lib/paths";
import { AccountForm } from "../account-form";
import { signIn } from "../actions";

export const metadata: Metadata = { title: "Sign in" };

export default async function SignIn({ searchParams }: PageProps<"/sign-in">) {
  const next = safeNext((await searchParams).next);
  return (
    <main>
      <h1>Sign in</h1>
      <AccountForm action={signIn} button="Sign in" next={next} />
      <p>
        New here? <Link href={`/sign-up/?next=${encodeURIComponent(next)}`}>Create an account</Link>
      </p>
    </main>
  );
}
