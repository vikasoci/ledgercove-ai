from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from .workflow import COMPARE, DOC, usd


def report_pdf(s):
    buf = BytesIO()
    d = SimpleDocTemplate(
        buf,
        pagesize=letter,
        title="LedgerCove financial review",
        author="LedgerCove",
        topMargin=50,
        bottomMargin=45,
        leftMargin=50,
        rightMargin=50,
    )
    flow = []

    def line(text, size=11, em=False):
        style = ParagraphStyle(
            "body",
            fontName="Helvetica-Bold" if em else "Helvetica",
            fontSize=size,
            textColor=colors.HexColor("#075451" if em else "#233F41"),
            leading=size * 1.3,
            spaceAfter=6,
        )
        flow.append(Paragraph(escape(text), style))

    def title(text):
        flow.append(Spacer(1, 9))
        line(text, 14, True)

    line("LEDGERCOVE    /    2025 DEMO HOUSEHOLD", 10, True)
    line(s["scope"], 24, True)
    line(f"Synthetic records   /   {s['created']} UTC   /   {s['id'][:8]}", 10)
    title("Review findings")
    for text in s["findings"]:
        line(text)
    if DOC in s["facts"]:
        title("Statement references")
        for x in s["facts"][DOC]["forms"]:
            line(f"{x['name']}  /  p. 1  /  {x['field']}   {usd(x['cents'])}", 10)
    if COMPARE in s["facts"]:
        line(
            "Comparison source: data/interest-postings.csv, separate from the cash-flow ledger.",
            9,
        )
    title("Human decision and follow-up")
    decision = s.get("decision") or {}
    if not s["applied"]:
        line("No record changes applied.")
    for a in s["proposals"]:
        line(
            (
                "Applied: "
                if s["applied"] and a["key"] in decision["selected"]
                else "Skipped: "
            )
            + a["label"]
        )
    if decision.get("note"):
        line("Reviewer note: " + decision["note"])
    if COMPARE in s["facts"]:
        line(
            "Ask your preparer to confirm any unexplained difference against the original bank postings."
        )
    line(
        "Preparation aid only. Review progress does not establish tax liability or filing eligibility.",
        9,
    )
    d.build(flow)
    return buf.getvalue()
