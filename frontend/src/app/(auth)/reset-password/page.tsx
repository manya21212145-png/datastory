"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { AuthShell, Field, Message, SubmitButton } from "@/components/AuthShell";
import { getSupabase } from "@/lib/supabase/client";

/** Reached from the password-reset email (via /auth/callback, which signs the user in). */
export default function ResetPasswordPage() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const form = new FormData(e.currentTarget);
    const password = String(form.get("password"));
    if (password.length < 8) return setError("Use at least 8 characters.");
    if (password !== String(form.get("confirm"))) return setError("The passwords don't match.");
    setBusy(true);
    try {
      const { error } = await getSupabase().auth.updateUser({ password });
      if (error) {
        setError("This reset link has expired. Please request a new one.");
        return;
      }
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Choose a new password">
      <form onSubmit={onSubmit} className="space-y-4">
        {error && <Message kind="error">{error}</Message>}
        <Field label="New password" name="password" type="password" autoComplete="new-password" minLength={8} required />
        <Field label="Confirm new password" name="confirm" type="password" autoComplete="new-password" required />
        <SubmitButton busy={busy}>Save password</SubmitButton>
      </form>
    </AuthShell>
  );
}
