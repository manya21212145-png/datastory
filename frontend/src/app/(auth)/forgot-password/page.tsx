"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthShell, Field, Message, SubmitButton } from "@/components/AuthShell";
import { getSupabase } from "@/lib/supabase/client";

export default function ForgotPasswordPage() {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const email = String(new FormData(e.currentTarget).get("email"));
    try {
      await getSupabase().auth.resetPasswordForEmail(email, {
        redirectTo: `${window.location.origin}/auth/callback?next=/reset-password`,
      });
      // Always show success, so this page can't reveal which emails have accounts
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title="Reset your password"
      subtitle="We'll email you a link to choose a new one."
      footer={<Link href="/login" className="font-medium text-brand-600 hover:underline">Back to sign in</Link>}
    >
      {done ? (
        <Message kind="success">If an account exists for that email, a reset link is on its way.</Message>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4">
          {error && <Message kind="error">{error}</Message>}
          <Field label="Email" name="email" type="email" autoComplete="email" required />
          <SubmitButton busy={busy}>Send reset link</SubmitButton>
        </form>
      )}
    </AuthShell>
  );
}
