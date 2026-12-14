"use client";

import { useEffect, useRef, useState } from "react";
import { ChartBody } from "@/components/charts/ChartView";
import { Button, Notice } from "@/components/analysis/shared";
import { type Analysis, type ChatMessage, askQuestion, listMessages } from "@/lib/analyses";

export function AskTab({ analysis }: { analysis: Analysis }) {
  const [messages, setMessages] = useState<ChatMessage[] | null>(null);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [remaining, setRemaining] = useState<number | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    listMessages(analysis.id).then(setMessages).catch((e: Error) => setError(e.message));
  }, [analysis.id]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages]);

  const nums = analysis.columns.filter((c) => c.type === "numeric").map((c) => c.name);
  const numeric = nums.find((n) => /revenue|sales|amount|price|profit|income|cost|total|value|salary/i.test(n)) ?? nums[0] ?? "revenue";
  const category = analysis.columns.find((c) => c.type === "categorical")?.name ?? "product";
  const hasDate = analysis.columns.some((c) => c.type === "datetime");
  const suggestions = [
    `What is the total ${numeric}?`,
    `Which ${category} has the highest ${numeric}?`,
    `Show the top 5 ${category}`,
    ...(hasDate ? [`Which month had the lowest ${numeric}?`] : []),
    `Identify unusual ${numeric} values`,
  ];

  async function ask(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    setBusy(true);
    setError(null);
    setQuestion("");
    setMessages((m) => [...(m ?? []), { role: "user", content: q }]);
    try {
      const answer = await askQuestion(analysis.id, q);
      setMessages((m) => [...(m ?? []), answer]);
      if (answer.remaining_today != null) setRemaining(answer.remaining_today);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't answer that.");
      setMessages((m) => (m ?? []).slice(0, -1));
      setQuestion(q);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="rounded-2xl border border-zinc-200 dark:border-zinc-800">
        <div className="max-h-[60vh] min-h-64 space-y-4 overflow-y-auto p-4" aria-live="polite">
          {messages?.length === 0 && (
            <div className="py-6 text-center">
              <p className="font-medium">Ask a question about your data</p>
              <p className="mt-1 text-sm text-zinc-500">Answers are calculated by Python from your file — the AI only works out what you&apos;re asking.</p>
            </div>
          )}
          {messages?.map((m, i) => (
            <div key={m.id ?? i} className={m.role === "user" ? "flex justify-end" : ""}>
              <div className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm ${
                m.role === "user" ? "bg-brand-600 text-white" : m.evidence_json?.supported === false ? "bg-amber-50 text-amber-900 dark:bg-amber-500/10 dark:text-amber-200" : "bg-zinc-100 dark:bg-zinc-900"
              }`}>
                <p className="whitespace-pre-wrap">{m.content}</p>
                {m.evidence_json?.chart && m.evidence_json.chart.points.length > 0 && (
                  <div className="mt-3 rounded-xl bg-white p-2 text-zinc-700 dark:bg-zinc-950 dark:text-zinc-300">
                    <p className="mb-1 text-xs font-medium">{m.evidence_json.chart.title}</p>
                    <ChartBody type={m.evidence_json.chart.type} points={m.evidence_json.chart.points} height={200} />
                  </div>
                )}
                {m.role === "assistant" && m.evidence_json?.evidence && m.evidence_json.evidence.length > 0 && (
                  <p className="mt-2 text-[11px] opacity-60">Calculated: {m.evidence_json.evidence.join("; ")}</p>
                )}
              </div>
            </div>
          ))}
          {busy && <p className="text-sm text-zinc-500">Calculating…</p>}
          <div ref={endRef} />
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(question);
          }}
          className="flex gap-2 border-t border-zinc-200 p-3 dark:border-zinc-800"
        >
          <label htmlFor="question" className="sr-only">Your question</label>
          <input
            id="question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={500}
            placeholder="e.g. Compare sales between Delhi and Mumbai"
            className="min-w-0 flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/30 dark:border-zinc-700 dark:bg-zinc-950"
          />
          <Button type="submit" disabled={!question.trim() || busy} aria-label="Send question">Ask</Button>
        </form>
      </div>
      {error && <div className="mt-3"><Notice kind="error">{error}</Notice></div>}
      <div className="mt-4 flex flex-wrap gap-2">
        {suggestions.map((s) => (
          <button key={s} onClick={() => ask(s)} disabled={busy}
            className="rounded-full border border-zinc-300 px-3 py-1.5 text-xs hover:border-brand-500 hover:text-brand-600 disabled:opacity-50 dark:border-zinc-700">
            {s}
          </button>
        ))}
      </div>
      <p className="mt-3 text-xs text-zinc-500">
        {remaining != null ? `${remaining} questions left today. ` : ""}Follow-up questions keep the conversation for this analysis.
      </p>
    </div>
  );
}
