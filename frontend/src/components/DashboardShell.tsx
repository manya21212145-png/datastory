"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, createContext, use, useEffect, useState, type ReactNode } from "react";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { getSupabase, isSupabaseConfigured } from "@/lib/supabase/client";

export type SessionUser = { id: string; email: string; name: string };

const UserContext = createContext<SessionUser | null>(null);
export const useUser = () => use(UserContext);

const nav = [
  { href: "/dashboard", label: "Overview" },
  { href: "/dashboard/datasets", label: "My Datasets" },
  { href: "/dashboard/new", label: "New Analysis" },
  { href: "/dashboard/reports", label: "Saved Reports" },
  { href: "/dashboard/history", label: "Analysis History" },
  { href: "/dashboard/settings", label: "Settings" },
  { href: "/dashboard/profile", label: "User Profile" },
];

export function DashboardShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<SessionUser | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (!isSupabaseConfigured) return;
    const supabase = getSupabase();
    supabase.auth.getUser().then(({ data }) => {
      if (!data.user) return router.replace("/login");
      setUser({
        id: data.user.id,
        email: data.user.email ?? "",
        name: (data.user.user_metadata?.display_name as string) || data.user.email?.split("@")[0] || "there",
      });
    });
    const { data: sub } = supabase.auth.onAuthStateChange((event) => {
      if (event === "SIGNED_OUT") router.replace("/login");
    });
    return () => sub.subscription.unsubscribe();
  }, [router]);

  async function signOut() {
    await getSupabase().auth.signOut();
    router.replace("/login");
    router.refresh();
  }

  const links = (
    // usePathname must sit inside Suspense on dynamic routes (Next.js 16 instant navigation)
    <Suspense fallback={<NavLinks pathname={null} onNavigate={() => setMenuOpen(false)} />}>
      <ActiveNavLinks onNavigate={() => setMenuOpen(false)} />
    </Suspense>
  );

  return (
    <UserContext value={user}>
      <div className="flex min-h-screen">
        {/* Sidebar (desktop) */}
        <aside className="hidden w-60 shrink-0 flex-col border-r border-zinc-200 bg-zinc-50 p-4 md:flex dark:border-zinc-800 dark:bg-zinc-900/50">
          <div className="mb-6 px-2">
            <Logo href="/dashboard" />
          </div>
          <nav aria-label="Main">{links}</nav>
          <div className="mt-auto border-t border-zinc-200 pt-4 dark:border-zinc-800">
            <p className="truncate px-2 text-sm font-medium">{user?.name ?? "…"}</p>
            <p className="truncate px-2 text-xs text-zinc-500">{user?.email}</p>
            <button onClick={signOut} className="mt-3 w-full rounded-lg px-3 py-2 text-left text-sm text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800">
              Sign out
            </button>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-14 items-center justify-between border-b border-zinc-200 px-4 dark:border-zinc-800">
            <button
              className="rounded-lg p-2 hover:bg-zinc-100 md:hidden dark:hover:bg-zinc-800"
              onClick={() => setMenuOpen((o) => !o)}
              aria-expanded={menuOpen}
              aria-label="Open menu"
            >
              <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <path d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
            <div className="md:hidden"><Logo href="/dashboard" /></div>
            <div className="ml-auto flex items-center gap-2">
              <ThemeToggle />
              <button onClick={signOut} className="rounded-lg px-3 py-2 text-sm hover:bg-zinc-100 md:hidden dark:hover:bg-zinc-800">
                Sign out
              </button>
            </div>
          </header>
          {menuOpen && (
            <nav aria-label="Main" className="border-b border-zinc-200 p-3 md:hidden dark:border-zinc-800">{links}</nav>
          )}
          <main className="flex-1 p-5 sm:p-8">
            {!isSupabaseConfigured ? (
              <p className="rounded-lg bg-amber-50 p-4 text-sm text-amber-800 dark:bg-amber-500/10 dark:text-amber-300">
                Supabase isn&apos;t connected yet. Add your keys to <code>frontend/.env.local</code>.
              </p>
            ) : (
              children
            )}
          </main>
        </div>
      </div>
    </UserContext>
  );
}

function ActiveNavLinks({ onNavigate }: { onNavigate: () => void }) {
  return <NavLinks pathname={usePathname()} onNavigate={onNavigate} />;
}

function NavLinks({ pathname, onNavigate }: { pathname: string | null; onNavigate: () => void }) {
  return (
    <ul className="space-y-1">
      {nav.map((item) => {
        const active =
          pathname !== null && (item.href === "/dashboard" ? pathname === item.href : pathname.startsWith(item.href));
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={`block rounded-lg px-3 py-2 text-sm ${
                active
                  ? "bg-brand-50 font-medium text-brand-700 dark:bg-brand-500/15 dark:text-brand-100"
                  : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
              }`}
            >
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

export function PageHeader({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-sm text-zinc-500">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function ComingSoon({ title, phase, text }: { title: string; phase: string; text: string }) {
  return (
    <>
      <PageHeader title={title} />
      <div className="rounded-2xl border border-dashed border-zinc-300 p-10 text-center dark:border-zinc-700">
        <p className="text-sm font-medium text-brand-600">{phase}</p>
        <p className="mx-auto mt-2 max-w-md text-sm text-zinc-500">{text}</p>
      </div>
    </>
  );
}
