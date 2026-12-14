"""PDF report generation (SRS FR-11).

Charts are drawn on the server with matplotlib from the same chart data the
dashboard uses, then assembled into a PDF with ReportLab.
"""

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from app.services.insights import TITLES, fmt  # noqa: E402

BRAND = "#4f46e5"
PALETTE = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#14b8a6", "#f97316", "#64748b"]


def _value(v) -> str:
    if isinstance(v, (int, float)):
        return fmt(v, 2) if isinstance(v, float) and abs(v) < 100 and v != int(v) else fmt(v)
    return str(v)


def chart_png(chart: dict) -> bytes | None:
    """Render one chart_data() result as a PNG."""
    points = chart.get("points") or []
    if not points:
        return None
    kind = chart["spec"]["type"]
    fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=150)
    try:
        if kind in ("bar", "histogram"):
            labels = [p["label"] for p in points]
            ax.bar(range(len(points)), [p["value"] or 0 for p in points], color=BRAND, width=0.7)
            ax.set_xticks(range(len(points)), labels, rotation=30 if len(labels) > 5 else 0, ha="right" if len(labels) > 5 else "center", fontsize=7)
        elif kind in ("line", "area"):
            labels = [p["label"] for p in points]
            ys = [p["value"] or 0 for p in points]
            ax.plot(range(len(points)), ys, color=BRAND, linewidth=2, marker="o", markersize=3)
            if kind == "area":
                ax.fill_between(range(len(points)), ys, color=BRAND, alpha=0.15)
            step = max(1, len(labels) // 10)
            ax.set_xticks(range(0, len(labels), step), labels[::step], rotation=30, ha="right", fontsize=7)
        elif kind in ("pie", "donut"):
            ax.pie([max(p["value"] or 0, 0) for p in points], labels=[p["label"] for p in points],
                   colors=PALETTE[: len(points)], autopct="%1.0f%%", textprops={"fontsize": 7},
                   wedgeprops={"width": 0.45} if kind == "donut" else None)
            ax.axis("equal")
        elif kind == "scatter":
            ax.scatter([p["x"] for p in points], [p["y"] for p in points], s=10, color=BRAND, alpha=0.6)
            ax.set_xlabel(chart["spec"].get("x"), fontsize=8)
            ax.set_ylabel(chart["spec"].get("y"), fontsize=8)
        elif kind == "box":
            stats = [{"label": p["label"], "whislo": p["min"], "q1": p["q1"], "med": p["median"], "q3": p["q3"],
                      "whishi": p["max"], "fliers": []} for p in points]
            ax.bxp(stats, showfliers=False, patch_artist=True, boxprops={"facecolor": "#e0e7ff", "edgecolor": BRAND})
            ax.tick_params(axis="x", labelsize=7, rotation=30)
        ax.tick_params(axis="y", labelsize=7)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: fmt(v)))
        if kind in ("pie", "donut"):
            ax.yaxis.set_major_formatter(matplotlib.ticker.NullFormatter())
        fig.tight_layout()
        buffer = io.BytesIO()
        fig.savefig(buffer, format="png")
        return buffer.getvalue()
    finally:
        plt.close(fig)


def build_pdf(*, title: str, dataset: dict, version: dict, profile: dict, kpis: list[dict],
              charts: list[dict], insights: list[dict], insights_source: str) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm, title=title, author="DataStory")
    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontName="Helvetica", fontSize=10.5, leading=15)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, textColor=colors.HexColor("#64748b"))
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=22, textColor=colors.HexColor("#111827"), alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=14, textColor=colors.HexColor(BRAND), spaceBefore=14)
    p = lambda text, style=body: Paragraph(escape(str(text)), style)  # noqa: E731

    def table(rows, widths, header=True):
        t = Table(rows, colWidths=widths, hAlign="LEFT")
        style = [("FONT", (0, 0), (-1, -1), "Helvetica", 9.5), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#e5e7eb")),
                 ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9.5)]
        t.setStyle(TableStyle(style))
        return t

    now = datetime.now(timezone.utc).astimezone().strftime("%d %b %Y, %H:%M")
    story = [p(title, h1), p(f"Generated by DataStory on {now}", small), Spacer(1, 8)]

    story += [p("Dataset information", h2), table([
        ["File", escape(dataset["file_name"])],
        ["Rows × columns", f"{fmt(profile.get('row_count', 0))} × {profile.get('column_count', 0)}"],
        ["Version", f"v{version.get('version_number', 1)}" + (" (cleaned copy)" if version.get("version_number", 1) > 1 else " (original upload)")],
        ["Uploaded", str(dataset.get("created_at", ""))[:10]],
    ], [45 * mm, 125 * mm], header=False)]
    log = version.get("transformation_log") or []
    if log:
        story.append(Spacer(1, 4))
        story.append(p("Cleaning applied: " + "; ".join(step.get("description", "") for step in log), small))

    story += [p("Analysis summary", h2), table([["Measure", "Value"]] + [[k["label"], _value(k["value"])] for k in kpis],
                                              [95 * mm, 75 * mm])]

    nums = profile.get("numeric_summary") or {}
    if nums:
        rows = [["Column", "Min", "Max", "Average", "Median", "Std dev"]]
        for col, s in nums.items():
            rows.append([col] + [_value(s.get(k)) if s.get(k) is not None else "–" for k in ("min", "max", "mean", "median", "std")])
        story += [p("Important statistics", h2), table(rows, [40 * mm] + [26 * mm] * 5)]

    first = True
    for chart in charts:
        png = chart_png(chart)
        if png:
            block = [p("Charts", h2)] if first else []
            block += [p(chart.get("title", ""), ParagraphStyle("ct", parent=body, fontName="Helvetica-Bold")),
                      Image(io.BytesIO(png), width=170 * mm, height=80 * mm), Spacer(1, 6)]
            story.append(KeepTogether(block))  # keeps the heading with its first chart
            first = False

    story.append(p("Insights", h2))
    if insights:
        for item in insights:
            label = TITLES.get(item["category"], item.get("title", ""))
            story.append(Paragraph(f"<b>{escape(label)}:</b> {escape(item['text'])}", body))
            story.append(Spacer(1, 3))
        source = "written by AI from verified calculations" if insights_source == "ai" else "generated from verified calculations"
        story.append(p(f"Insights were {source}. Every number comes from the dataset.", small))
    else:
        story.append(p("No insights were generated for this analysis."))

    quality = [f"Duplicate rows: {profile.get('duplicate_rows', 0)}",
               f"Empty values: {profile.get('total_missing', 0)}"] + list(profile.get("warnings") or [])
    story += [p("Data-quality findings", h2)] + [p("• " + q) for q in quality]

    story += [p("Final observations", h2), p(
        "These results describe the data as uploaded" + (" after the cleaning steps listed above" if log else "") +
        ". Correlations show that values move together, not that one causes the other. "
        "Small datasets or many empty values make patterns less reliable.")]

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#94a3b8"))
        canvas.drawString(18 * mm, 10 * mm, "DataStory — Don't Just See Data. Understand Its Story.")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc_.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
