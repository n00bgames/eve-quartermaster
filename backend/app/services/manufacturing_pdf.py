"""Manufacturing exports. Read-only, no receipt or image persistence."""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import Response
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import CondPageBreak, LongTable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, TableStyle


class Purchase(BaseModel):
    item: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    quantity: int = Field(gt=0, le=2147483647)
    price: Decimal = Field(gt=0, max_digits=15, decimal_places=2, allow_inf_nan=False)
    stamp: str = Field(default="", max_length=32)


class Purchases(BaseModel):
    rows: list[Purchase] = Field(min_length=1, max_length=1000)


def amount(value):
    return Decimal(str(value or 0))


def isk(value, digits=2):
    if value is None:
        return "—"
    rounded = amount(value).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return f"{rounded:,.{digits}f}"


def qty(value):
    return f"{amount(value):,.4f}".rstrip("0").rstrip(".")


class Report:
    def __init__(self, title):
        self.title = title
        self.story = []
        for face, file in (("EQMBody", "Vera.ttf"), ("EQMBold", "VeraBd.ttf")):
            if face not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(face, str(Path(rl_config.__file__).parent / "fonts" / file)))

    def text(self, value, size=8.5, bold=False, color="#21354b", right=False):
        style = ParagraphStyle("text", fontName="EQMBold" if bold else "EQMBody",
                               fontSize=size, leading=size * 1.38, textColor=colors.HexColor(color),
                               alignment=2 if right else 0)
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)

    def heading(self, value, size=12):
        line = self.text(value, size, True)
        line.keepWithNext = True
        self.story.extend([CondPageBreak(85), Spacer(1, 10), line, Spacer(1, 6)])

    def table(self, headers, rows, widths, numeric=()):
        cells = [[self.text(h, 7.5, True, "#ffffff", i in numeric) for i, h in enumerate(headers)]]
        cells.extend([self.text(v, 8, right=i in numeric) for i, v in enumerate(row)] for row in rows)
        table = LongTable(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243b53")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#eef3f7"), colors.white]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        self.story.append(table)

    def page(self, canvas, doc):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#142538"))
        canvas.rect(0, A4[1] - 49, A4[0], 49, fill=1, stroke=0)
        canvas.setFont("EQMBold", 10)
        canvas.setFillColor(colors.HexColor("#efc369"))
        canvas.drawString(36, A4[1] - 30, "EQM    /    MANUFACTURING")
        canvas.setFillColor(colors.white)
        canvas.drawRightString(A4[0] - 36, A4[1] - 30, self.title)
        canvas.setFillColor(colors.HexColor("#52667c"))
        canvas.setFont("EQMBody", 8)
        canvas.drawString(36, 24, "EVE Quartermaster     /     Amounts in ISK")
        canvas.drawRightString(A4[0] - 36, 24, f"Page {doc.page}")
        canvas.restoreState()

    def download(self, filename):
        output = BytesIO()
        doc = SimpleDocTemplate(output, pagesize=A4, title=self.title, author="EVE Quartermaster",
                                leftMargin=32, rightMargin=32, topMargin=59, bottomMargin=40)
        doc.build(self.story, onFirstPage=self.page, onLaterPages=self.page)
        return Response(output.getvalue(), media_type="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="{filename}.pdf"',
            "Cache-Control": "private, no-store",
        })


def purchase_pdf(data: Purchases):
    report = Report("Market purchases")
    groups = defaultdict(list)
    for row in data.rows:
        groups[" ".join(row.item.split()).lower()].append(row)
    total = sum(r.price * r.quantity for r in data.rows)
    report.heading(f"{isk(total)} ISK paid", 17)
    report.story.append(report.text(
        f"{len(data.rows)} purchases across {len(groups)} items. Average unit cost equals total paid divided by units purchased."))
    summary = []
    for _, rows in sorted(groups.items()):
        units = sum(r.quantity for r in rows)
        paid = sum(r.quantity * r.price for r in rows)
        summary.append([rows[0].item, len(rows), qty(units), isk(paid / units, 6), isk(paid)])
    report.heading("Cost by item")
    report.table(["Item", "Buys", "Quantity", "Avg. ISK / unit", "Total paid"], summary,
                 [155, 42, 86, 114, 121], (1, 2, 3, 4))
    if 18 < len(summary) <= 30:
        report.story.append(PageBreak())
    report.heading("Individual purchases")
    report.story.append(report.text("Amounts use the reviewed unit price. Rounded wallet figures may differ by a fraction of an ISK."))
    report.story.append(Spacer(1, 6))
    report.table(["Date / time", "Item", "Quantity", "ISK / unit", "Total paid"],
                 [[r.stamp or "—", r.item, qty(r.quantity), isk(r.price), isk(r.price * r.quantity)] for r in data.rows],
                 [97, 134, 76, 95, 116], (2, 3, 4))
    return report.download("eqm-market-purchases")


def job_pdf(jobs, categories):
    report = Report("Manufacturing jobs")
    for index, job in enumerate(jobs):
        if index:
            report.story.append(PageBreak())
        report.heading(job["name"], 17)
        report.story.append(report.text("   /   ".join([
            f'Job #{job["id"]}', job["status"].title(), job.get("facility") or "No facility",
            job.get("created_by_display_name") or "Unknown operator"])))
        report.heading(f'{qty(job["output_quantity"])} × {job.get("output_type_name") or "Output"}')
        report.story.append(report.text(
            f'Activities   {", ".join(job.get("activity_flags") or ["manufacturing"])}     '
            f'Start   {job.get("date_started") or "—"} {job.get("time_started") or ""}     '
            f'Duration   {job.get("time_to_run") or "—"}'))
        details = [f'{key.replace("_", " ").upper()}  {job[key]}' for key in
                   ("research_runs", "me_start", "me_target", "te_start", "te_target", "copy_runs",
                    "invention_runs", "invention_successes") if job.get(key) is not None]
        if details:
            report.story.append(report.text("    /    ".join(details)))
        run = amount(job.get("cost_to_run"))
        items = job["items"]
        paid = run + sum(amount(i["quantity"]) * amount(i["price_paid"]) for i in items)
        current = run + sum(amount(i["quantity"]) * amount(i["unit_price"]) for i in items)
        sale = job.get("output_sale_price")
        report.heading("Job totals")
        report.table(["Run cost", "Current value", "Total paid", "Savings"],
                     [[isk(run), isk(current), isk(paid), isk(current - paid)]], [122, 132, 132, 132], (0, 1, 2, 3))
        report.story.append(Spacer(1, 7))
        report.story.append(report.text(
            f'Outcome   {job["output_disposition"].title()}     Sale   {isk(sale)}     '
            f'Sale margin   {isk(amount(sale) - paid if sale is not None else None)}'))
        if any(i["price_paid"] is None or i["unit_price"] is None for i in items):
            report.story.append(report.text("Missing prices are marked with a dash and count as zero in ledger totals."))
        if items:
            report.heading("Build inputs")
            report.table(["Category", "Item", "Quantity", "Current / unit", "Paid / unit", "Total paid"],
                         [[categories.get(i["category"], i["category"]), i["item_name"], qty(i["quantity"]),
                           isk(i["unit_price"]), isk(i["price_paid"]),
                           isk(amount(i["quantity"]) * amount(i["price_paid"]) if i["price_paid"] is not None else None)]
                          for i in items], [69, 121, 68, 84, 80, 96], (2, 3, 4, 5))
        for label, note in [("Notes", job.get("notes")), ("Outcome notes", job.get("output_sale_notes"))]:
            if note:
                report.heading(label)
                report.story.append(report.text(note))
    return report.download(f'eqm-job-{jobs[0]["id"]}' if len(jobs) == 1 else "eqm-job-ledger")
