"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthShell, Field, Message, SubmitButton } from "@/components/AuthShell";
import { getSupabase } from "@/lib/supabase/client";

export default function SignupPage() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const form = new FormData(e.currentTarget);
    const password = String(form.get("password"));
    if (password.length < 8) {
      setError("Use at least 8 characters for your password.");
      return;
    }
    if (password !== String(form.get("confirm"))) {
      setError("The passwords don't match.");
      return;
    }
    setBusy(true);
    const email = String(form.get("email"));
    try {
      const { error } = await getSupabase().auth.signUp({
        email,
        password,
        options: {
          data: { display_name: String(form.get("name")).trim() },
          emailRedirectTo: `${window.location.origin}/auth/callback?next=/dashboard`,
        },
      });
      if (error) {
        setError(error.message);
        return;
      }
      setSentTo(email);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  if (sentTo) {
    return (
      <AuthShell title="Check your email" footer={<Link href="/login" className="font-medium text-brand-600 hover:underline">Back to sign in</Link>}>
        <Message kind="success">
          We sent a confirmation link to <strong>{sentTo}</strong>. Open it to activate your account.
        </Message>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Create your account"
      subtitle="Free workspace for your datasets and reports."
      footer={<>Already have an account? <Link href="/login" className="font-medium text-brand-600 hover:underline">Sign in</Link></>}
    >
      <form onSubmit={onSubmit} className="space-y-4">
        {error && <Message kind="error">{error}</Message>}
        <Field label="Name" name="name" autoComplete="name" required />
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Password" name="password" type="password" autoComplete="new-password" minLength={8} required />
        <Field label="Confirm password" name="confirm" type="password" autoComplete="new-password" required />
        <SubmitButton busy={busy}>Create account</SubmitButton>
      </form>
    </AuthShell>
  );
}
