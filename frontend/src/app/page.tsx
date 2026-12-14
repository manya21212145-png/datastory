import Link from "next/link";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";

const steps = [
  { n: "1", title: "Upload", text: "Drop in a CSV or Excel file. Nothing to install, no formulas to write." },
  { n: "2", title: "Review", text: "See missing values, duplicates and odd entries, and fix them with one click." },
  { n: "3", title: "Understand", text: "Get charts, key numbers and plain-language insights, then ask your own questions." },
];

const features = [
  { title: "Automatic profiling", text: "Column types, missing values, duplicates, outliers and summary statistics in seconds." },
  { title: "Safe cleaning", text: "Preview every fix before applying it. Your original file is never changed." },
  { title: "Smart charts", text: "Chart suggestions that match your columns, with filters, sorting and downloads." },
  { title: "Grounded AI insights", text: "Explanations built only on calculated numbers, with every figure traceable." },
  { title: "Ask Your Data", text: "Type a question like “Which month had the lowest revenue?” and get a checked answer." },
  { title: "PDF reports", text: "Export a clean report for class, a client or your manager." },
];

const bars = [42, 58, 51, 73, 66, 88, 79];

export default function Home() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-10 border-b border-zinc-200/70 bg-white/80 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/80">
        <nav className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5">
          <Logo />
          <div className="hidden gap-7 text-sm text-zinc-600 sm:flex dark:text-zinc-400">
            <a href="#how" className="hover:text-zinc-900 dark:hover:text-white">How it works</a>
            <a href="#features" className="hover:text-zinc-900 dark:hover:text-white">Features</a>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link href="/login" className="rounded-lg px-3 py-2 text-sm font-medium hover:bg-zinc-100 dark:hover:bg-zinc-800">
              Sign in
            </Link>
            <Link href="/signup" className="rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-700">
              Get started
            </Link>
          </div>
        </nav>
      </header>

      <main className="flex-1">
        <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 py-20 lg:grid-cols-2 lg:py-28">
          <div className="fade-in">
            <p className="mb-4 inline-block rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700 dark:bg-brand-500/15 dark:text-brand-100">
              CSV and Excel analysis, no code needed
            </p>
            <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
              Your Data Has a Story. <span className="text-brand-600">Let&apos;s Discover It.</span>
            </h1>
            <p className="mt-5 max-w-xl text-lg text-zinc-600 dark:text-zinc-400">
              Upload a spreadsheet and DataStory checks its quality, runs the statistics, draws the charts and explains what
              it found in plain language.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/signup" className="rounded-xl bg-brand-600 px-5 py-3 font-medium text-white hover:bg-brand-700">
                Upload your dataset
              </Link>
              <a href="#how" className="rounded-xl border border-zinc-300 px-5 py-3 font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-900">
                See how it works
              </a>
            </div>
          </div>

          {/* Example dashboard (illustrative sample data) */}
          <div className="fade-in rounded-2xl border border-zinc-200 bg-zinc-50 p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900" aria-label="Example dashboard with sample data">
            <div className="mb-4 flex items-center justify-between">
              <p className="text-sm font-medium">sales_2026.xlsx</p>
              <span className="text-xs text-zinc-500">Sample data</span>
            </div>
            <div className="grid grid-cols-3 gap-3">
              {[
                ["Revenue", "₹12.4L"],
                ["Orders", "1,284"],
                ["Top region", "North"],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl bg-white p-3 dark:bg-zinc-950">
                  <p className="text-xs text-zinc-500">{label}</p>
                  <p className="mt-1 text-lg font-semibold">{value}</p>
                </div>
              ))}
            </div>
            <div className="mt-3 rounded-xl bg-white p-4 dark:bg-zinc-950">
              <p className="mb-3 text-xs text-zinc-500">Monthly revenue</p>
              <div className="flex h-32 items-end gap-2">
                {bars.map((h, i) => (
                  <div key={i} className="flex-1 rounded-t-md bg-brand-500/80" style={{ height: `${h}%` }} />
                ))}
              </div>
            </div>
            <div className="mt-3 rounded-xl border-l-4 border-brand-500 bg-white p-3 text-sm dark:bg-zinc-950">
              <span className="font-medium">Insight: </span>
              June had the highest revenue, 11% above May. 3 rows are missing a region.
            </div>
          </div>
        </section>

        <section id="how" className="border-t border-zinc-200 bg-zinc-50 py-20 dark:border-zinc-800 dark:bg-zinc-900/40">
          <div className="mx-auto max-w-6xl px-5">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">How it works</h2>
            <div className="mt-10 grid gap-6 sm:grid-cols-3">
              {steps.map((s) => (
                <div key={s.n} className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
                  <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-600 text-sm font-semibold text-white">{s.n}</span>
                  <h3 className="mt-4 font-semibold">{s.title}</h3>
                  <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">{s.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="features" className="py-20">
          <div className="mx-auto max-w-6xl px-5">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">Everything you need to understand a dataset</h2>
            <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {features.map((f) => (
                <div key={f.title} className="rounded-2xl border border-zinc-200 p-6 dark:border-zinc-800">
                  <h3 className="font-semibold">{f.title}</h3>
                  <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">{f.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-zinc-200 py-8 text-sm text-zinc-500 dark:border-zinc-800">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-5 sm:flex-row">
          <p>DataStory — Don&apos;t Just See Data. Understand Its Story.</p>
          <div className="flex gap-5">
            <Link href="/login" className="hover:text-zinc-900 dark:hover:text-white">Sign in</Link>
            <Link href="/signup" className="hover:text-zinc-900 dark:hover:text-white">Create account</Link>
            <a href="#features" className="hover:text-zinc-900 dark:hover:text-white">Features</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
