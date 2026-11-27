import os
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.units import inch

from src.utils import load_excel, get_master_companies, find_col, get_year_col

NAVY = colors.HexColor("#0F2537")

def trend_arrow(series: pd.Series, lower_is_better: bool = False) -> tuple[str, str, str]:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return "N/A", "▶", "#546E7A"
    curr = float(s.iloc[-1])
    if len(s) < 2 or s.iloc[-2] == 0:
        return f"{curr:.2f}", "▶", "#546E7A"
    prev = float(s.iloc[-2])
    pct_chg = ((curr - prev) / abs(prev)) * 100.0

    if abs(pct_chg) <= 2.0:
        return f"{curr:.2f} ({pct_chg:+.1f}%)", "▶", "#546E7A"
    improved = (pct_chg < -2.0) if lower_is_better else (pct_chg > 2.0)
    if improved:
        return f"{curr:.2f} ({pct_chg:+.1f}%)", "▲", "#1B5E20"
    return f"{curr:.2f} ({pct_chg:+.1f}%)", "▼", "#B71C1C"

def run_portfolio_summary():
    os.makedirs("reports/portfolio", exist_ok=True)
    companies = get_master_companies().sort_values("ticker")
    pnl = load_excel("profitandloss.xlsx")
    ratios = load_excel("financial_ratios.xlsx")

    for df in [pnl, ratios]:
        ccol = find_col(df, ["company_id", "id", "ticker"])
        ycol = get_year_col(df)
        if ccol and ycol:
            df.sort_values([ccol, ycol], inplace=True)

    out_path = "reports/portfolio/portfolio_summary.pdf"
    doc = SimpleDocTemplate(out_path, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    story = []

    hdr_style = ParagraphStyle("PHdr", fontSize=18, textColor=colors.white, fontName="Helvetica-Bold", leading=22)
    sub_style = ParagraphStyle("PSub", fontSize=11, textColor=colors.HexColor("#CFD8DC"), leading=14)
    lbl_style = ParagraphStyle("PLbl", fontSize=10, textColor=colors.HexColor("#37474F"), fontName="Helvetica-Bold")

    for idx, (_, crow) in enumerate(companies.iterrows()):
        cid = crow["company_id"]
        ticker = str(crow["ticker"])
        cname = str(crow["company_name"])
        sector = str(crow["sector"])

        c_pnl = pnl[pnl[find_col(pnl, ["company_id", "id", "ticker"])] == cid]
        c_rat = ratios[ratios[find_col(ratios, ["company_id", "id", "ticker"])] == cid]

        def get_col_s(df, cands):
            col = find_col(df, cands)
            return df[col] if col else pd.Series(dtype=float)

        metrics = [
            ("Revenue", trend_arrow(get_col_s(c_pnl, ["sales", "revenue"]))),
            ("Net Profit (PAT)", trend_arrow(get_col_s(c_pnl, ["net_profit", "pat"]))),
            ("Operating Margin (OPM %)", trend_arrow(get_col_s(c_pnl, ["opm", "operating_margin"]))),
            ("Return on Equity (ROE %)", trend_arrow(get_col_s(c_rat, ["roe"]))),
            ("Return on Capital (ROCE %)", trend_arrow(get_col_s(c_rat, ["roce"]))),
            ("Debt / Equity Ratio", trend_arrow(get_col_s(c_rat, ["debt_to_equity", "d_e"]), lower_is_better=True)),
        ]

        banner = Table(
            [[Paragraph(f"{ticker} — {cname}", hdr_style)], [Paragraph(f"Sector: {sector} | Page {idx + 1} of {len(companies)}", sub_style)]],
            colWidths=[7.2 * inch]
        )
        banner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), NAVY),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ]))
        story.append(banner)
        story.append(Spacer(1, 20))

        kpi_rows = [[
            Paragraph("<b>KPI Metric</b>", lbl_style),
            Paragraph("<b>Latest Value (YoY Change)</b>", lbl_style),
            Paragraph("<b>YoY Trend</b>", lbl_style),
        ]]
        for mname, (val_str, arrow, hex_col) in metrics:
            kpi_rows.append([
                Paragraph(mname, lbl_style),
                Paragraph(f"<font size='11'>{val_str}</font>", ParagraphStyle("V")),
                Paragraph(f"<font size='14' color='{hex_col}'><b>{arrow}</b></font>", ParagraphStyle("A")),
            ])

        tbl = Table(kpi_rows, colWidths=[2.8 * inch, 3.0 * inch, 1.4 * inch])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECEFF1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#B0BEC5")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ]))
        story.append(tbl)

        if idx < len(companies) - 1:
            story.append(PageBreak())

    doc.build(story)
    print(f"[Portfolio Summary] Generated {len(companies)}-page PDF at {out_path}")

if __name__ == "__main__":
    run_portfolio_summary()
