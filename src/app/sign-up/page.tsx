import type { Metadata } from "next";
import Link from "next/link";
import { safeNext, signInPath } from "../../lib/paths";
import { AccountForm } from "../account-form";
import { signUp } from "../actions";
import { NoAccounts } from "../no-accounts";

export const metadata: Metadata = { title: "Create an account" };

export default async function SignUp({ searchParams }: PageProps<"/sign-up">) {
  const next = safeNext((await searchParams).next);
  if (process.env.DEMO_ONLY) return <NoAccounts />;
  return (
    <main>
      <h1>Create an account</h1>
      <p>It keeps your answers, so you can go on from any device.</p>
      <AccountForm action={signUp} button="Create account" next={next} isNew />
      <p>
        Have an account? <Link href={signInPath(next)}>Sign in</Link>
      </p>
    </main>
  );
}
