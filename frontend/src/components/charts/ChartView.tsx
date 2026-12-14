"use client";

import { useRef } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Line, LineChart, Pie, PieChart, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip, XAxis, YAxis,
} from "recharts";
import type { ChartPoint, ChartResult, ChartType } from "@/lib/analyses";

export const COLORS = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#14b8a6", "#f97316", "#64748b"];

/** Axis labels in Indian units: 12,00,000 -> 12L, 2,50,00,000 -> 2.5Cr */
export function compact(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e7) return `${+(v / 1e7).toFixed(1)}Cr`;
  if (a >= 1e5) return `${+(v / 1e5).toFixed(1)}L`;
  if (a >= 1e3) return `${+(v / 1e3).toFixed(1)}K`;
  return `${+v.toFixed(2)}`;
}

export const full = (v: unknown) =>
  typeof v === "number" ? v.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : String(v ?? "–");

const axis = { fontSize: 11, fill: "currentColor", opacity: 0.65 };
const tooltipStyle = {
  contentStyle: { borderRadius: 10, border: "1px solid #e4e4e7", fontSize: 12, color: "#18181b" },
  formatter: (v: unknown) => full(v),
};

function BoxPlot({ points }: { points: ChartPoint[] }) {
  const lo = Math.min(...points.map((p) => p.min ?? 0));
  const hi = Math.max(...points.map((p) => p.max ?? 0));
  const W = 600, H = 260, padL = 56, padB = 34, padT = 10;
  const y = (v: number) => padT + (H - padT - padB) * (1 - (v - lo) / (hi - lo || 1));
  const band = (W - padL - 10) / points.length;
  const ticks = Array.from({ length: 5 }, (_, i) => lo + ((hi - lo) * i) / 4);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-full w-full" role="img" aria-label="Box plot">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={padL} x2={W - 10} y1={y(t)} y2={y(t)} stroke="currentColor" opacity={0.08} />
          <text x={padL - 6} y={y(t) + 4} textAnchor="end" fontSize={11} fill="currentColor" opacity={0.65}>{compact(t)}</text>
        </g>
      ))}
      {points.map((p, i) => {
        const cx = padL + band * i + band / 2;
        const w = Math.min(46, band * 0.5);
        return (
          <g key={p.label}>
            <title>{`${p.label}: min ${full(p.min)}, Q1 ${full(p.q1)}, median ${full(p.median)}, Q3 ${full(p.q3)}, max ${full(p.max)}${p.outliers ? `, ${p.outliers} outlier(s)` : ""}`}</title>
            <line x1={cx} x2={cx} y1={y(p.max!)} y2={y(p.min!)} stroke={COLORS[0]} />
            <line x1={cx - w / 4} x2={cx + w / 4} y1={y(p.max!)} y2={y(p.max!)} stroke={COLORS[0]} />
            <line x1={cx - w / 4} x2={cx + w / 4} y1={y(p.min!)} y2={y(p.min!)} stroke={COLORS[0]} />
            <rect x={cx - w / 2} y={y(p.q3!)} width={w} height={Math.max(1, y(p.q1!) - y(p.q3!))} fill={COLORS[0]} fillOpacity={0.18} stroke={COLORS[0]} rx={3} />
            <line x1={cx - w / 2} x2={cx + w / 2} y1={y(p.median!)} y2={y(p.median!)} stroke={COLORS[0]} strokeWidth={2.5} />
            <text x={cx} y={H - 12} textAnchor="middle" fontSize={11} fill="currentColor" opacity={0.75}>
              {String(p.label).length > 12 ? `${String(p.label).slice(0, 11)}…` : p.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function ChartBody({ type, points, height = 260 }: { type: ChartType; points: ChartPoint[]; height?: number }) {
  if (!points.length) {
    return <p className="flex items-center justify-center text-sm text-zinc-500" style={{ height }}>No data to show.</p>;
  }
  const rotate = points.length > 6;
  const xAxis = (
    <XAxis dataKey="label" tick={axis} interval={0} angle={rotate ? -30 : 0} textAnchor={rotate ? "end" : "middle"} height={rotate ? 60 : 30} />
  );
  const yAxis = <YAxis tick={axis} tickFormatter={compact} width={52} />;
  const grid = <CartesianGrid strokeDasharray="3 3" stroke="currentColor" strokeOpacity={0.08} vertical={false} />;

  return (
    <div style={{ height }}>
      {type === "box" ? (
        <BoxPlot points={points} />
      ) : (
        <ResponsiveContainer width="100%" height="100%">
          {type === "line" ? (
            <LineChart data={points} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              {grid}{xAxis}{yAxis}
              <Tooltip {...tooltipStyle} />
              <Line type="monotone" dataKey="value" name="Value" stroke={COLORS[0]} strokeWidth={2.5} dot={{ r: 3 }} />
            </LineChart>
          ) : type === "area" ? (
            <AreaChart data={points} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              {grid}{xAxis}{yAxis}
              <Tooltip {...tooltipStyle} />
              <Area type="monotone" dataKey="value" name="Value" stroke={COLORS[0]} fill={COLORS[0]} fillOpacity={0.15} strokeWidth={2} />
            </AreaChart>
          ) : type === "pie" || type === "donut" ? (
            <PieChart>
              <Tooltip {...tooltipStyle} />
              <Pie
                data={points.map((p, i) => ({ ...p, fill: COLORS[i % COLORS.length] }))}
                dataKey="value"
                nameKey="label"
                innerRadius={type === "donut" ? "55%" : 0}
                outerRadius="80%"
                paddingAngle={type === "donut" ? 2 : 0}
                label={(e: { name?: string; percent?: number }) => `${e.name} ${Math.round((e.percent ?? 0) * 100)}%`}
                labelLine={false}
                fontSize={11}
              />
            </PieChart>
          ) : type === "scatter" ? (
            <ScatterChart margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              {grid}
              <XAxis type="number" dataKey="x" tick={axis} tickFormatter={compact} />
              <YAxis type="number" dataKey="y" tick={axis} tickFormatter={compact} width={52} />
              <Tooltip {...tooltipStyle} cursor={{ strokeDasharray: "3 3" }} />
              <Scatter data={points} fill={COLORS[0]} fillOpacity={0.6} />
            </ScatterChart>
          ) : (
            <BarChart data={points} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              {grid}{xAxis}{yAxis}
              <Tooltip {...tooltipStyle} cursor={{ fill: "currentColor", fillOpacity: 0.05 }} />
              <Bar dataKey="value" name={type === "histogram" ? "Rows" : "Value"} fill={COLORS[0]} radius={[4, 4, 0, 0]} />
            </BarChart>
          )}
        </ResponsiveContainer>
      )}
    </div>
  );
}

/** Save the chart's SVG as a PNG (white background), without any extra library. */
async function downloadPng(container: HTMLElement, name: string) {
  const svg = container.querySelector("svg.recharts-surface, svg[role='img']") as SVGSVGElement | null;
  if (!svg) return;
  const { width, height } = svg.getBoundingClientRect();
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));
  clone.style.color = "#27272a";
  const blob = new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml" });
  const url = URL.createObjectURL(blob);
  const img = new Image();
  img.onload = () => {
    const scale = 2;
    const canvas = document.createElement("canvas");
    canvas.width = width * scale;
    canvas.height = height * scale;
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    URL.revokeObjectURL(url);
    const a = document.createElement("a");
    a.download = `${name.replace(/[^\w\- ]+/g, "_") || "chart"}.png`;
    a.href = canvas.toDataURL("image/png");
    a.click();
  };
  img.src = url;
}

export function ChartCard({
  result, height = 260, actions,
}: { result: ChartResult; height?: number; actions?: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate font-medium">{result.title}</h3>
          {result.correlation != null && (
            <p className="text-xs text-zinc-500">Correlation: {result.correlation.toFixed(2)} (a link, not proof of cause)</p>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          {actions}
          <button
            onClick={() => ref.current && downloadPng(ref.current, result.title)}
            className="rounded-md px-2 py-1 text-xs text-zinc-500 hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-white"
            aria-label={`Download ${result.title} as an image`}
            title="Download PNG"
          >
            ⤓ PNG
          </button>
        </div>
      </div>
      <div ref={ref} className="text-zinc-700 dark:text-zinc-300">
        {result.error ? (
          <p className="flex items-center justify-center text-sm text-red-600" style={{ height }}>{result.error}</p>
        ) : (
          <ChartBody type={result.spec.type} points={result.points} height={height} />
        )}
      </div>
      {result.note && <p className="mt-2 text-xs text-zinc-500">{result.note}</p>}
    </div>
  );
}
