import os
import re
import pandas as pd
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import inch

from src.utils import load_excel, get_master_companies, find_col, get_year_col, OUTPUT_DIR

NAVY = colors.HexColor("#0F2537")

def run_sector_reports():
    os.makedirs("reports/sector", exist_ok=True)
    companies = get_master_companies()
    pnl = load_excel("profitandloss.xlsx")
    ratios = load_excel("financial_ratios.xlsx")
    cf_intel = pd.read_excel(os.path.join(OUTPUT_DIR, "cashflow_intelligence.xlsx"))

    for df in [pnl, ratios]:
        ccol = find_col(df, ["company_id", "id", "ticker"])
        ycol = get_year_col(df)
        if ccol and ycol:
            df.sort_values([ccol, ycol], inplace=True)

    lat_pnl = pnl.groupby(find_col(pnl, ["company_id", "id", "ticker"])).last().reset_index()
    lat_rat = ratios.groupby(find_col(ratios, ["company_id", "id", "ticker"])).last().reset_index()

    merged = companies.merge(lat_pnl, on="company_id", how="left", suffixes=("", "_pnl"))
    merged = merged.merge(lat_rat, on="company_id", how="left", suffixes=("", "_rat"))
    merged = merged.merge(cf_intel[["company_id", "cfo_quality_score", "capex_intensity_pct", "capital_allocation_label"]], on="company_id", how="left")

    sales_col = find_col(merged, ["sales", "revenue"])
    pat_col = find_col(merged, ["net_profit", "pat"])
    opm_col = find_col(merged, ["opm", "operating_margin"])
    roe_col = find_col(merged, ["roe"])
    roce_col = find_col(merged, ["roce"])
    de_col = find_col(merged, ["debt_to_equity", "d_e"])

    hdr_style = ParagraphStyle("SHdr", fontSize=14, textColor=colors.white, fontName="Helvetica-Bold")
    cell_style = ParagraphStyle("SCell", fontSize=8, leading=10, wordWrap="CJK")
    th_style = ParagraphStyle("STh", fontSize=8, textColor=colors.white, fontName="Helvetica-Bold", leading=10)

    sectors = sorted(merged["sector"].dropna().unique())
    for sec in sectors:
        sec_df = merged[merged["sector"] == sec].sort_values("ticker")
        safe_sec = re.sub(r"[^A-Za-z0-9]+", "_", sec).strip("_")
        out_path = os.path.join("reports/sector", f"{safe_sec}_report.pdf")

        doc = SimpleDocTemplate(out_path, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=22, bottomMargin=22)
        story = []

        banner = Table([[Paragraph(f"SECTOR REPORT: {sec.upper()} ({len(sec_df)} Companies)", hdr_style)]], colWidths=[10.8 * inch])
        banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10), ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
        story.append(banner)
        story.append(Spacer(1, 10))

        def med(col):
            if not col or col not in sec_df.columns:
                return "N/A"
            s = pd.to_numeric(sec_df[col], errors="coerce").dropna()
            return f"{s.median():.2f}" if not s.empty else "N/A"

        med_data = [
            [Paragraph("<b>Median Revenue</b>", cell_style), Paragraph("<b>Median PAT</b>", cell_style), Paragraph("<b>Median OPM (%)</b>", cell_style),
             Paragraph("<b>Median ROE (%)</b>", cell_style), Paragraph("<b>Median ROCE (%)</b>", cell_style), Paragraph("<b>Median D/E</b>", cell_style),
             Paragraph("<b>Median CFO Quality</b>", cell_style), Paragraph("<b>Median CapEx %</b>", cell_style)],
            [Paragraph(med(sales_col), cell_style), Paragraph(med(pat_col), cell_style), Paragraph(med(opm_col), cell_style),
             Paragraph(med(roe_col), cell_style), Paragraph(med(roce_col), cell_style), Paragraph(med(de_col), cell_style),
             Paragraph(med("cfo_quality_score"), cell_style), Paragraph(med("capex_intensity_pct"), cell_style)],
        ]
        med_tbl = Table(med_data, colWidths=[1.35 * inch] * 8)
        med_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECEFF1")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B0BEC5")),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(med_tbl)
        story.append(Spacer(1, 12))

        headers = ["Ticker", "Company Name", "Revenue", "Net Profit", "OPM %", "ROE %", "ROCE %", "D/E", "CFO Qual.", "Alloc. Pattern"]
        rows = [[Paragraph(h, th_style) for h in headers]]

        def fmt_v(r, col, f="{:.1f}"):
            if not col or pd.isna(r.get(col)):
                return "-"
            return f.format(float(r[col]))

        for _, r in sec_df.iterrows():
            rows.append([
                Paragraph(str(r["ticker"]), cell_style),
                Paragraph(str(r["company_name"]), cell_style),
                Paragraph(fmt_v(r, sales_col, "{:,.0f}"), cell_style),
                Paragraph(fmt_v(r, pat_col, "{:,.0f}"), cell_style),
                Paragraph(fmt_v(r, opm_col, "{:.1f}%"), cell_style),
                Paragraph(fmt_v(r, roe_col, "{:.1f}%"), cell_style),
                Paragraph(fmt_v(r, roce_col, "{:.1f}%"), cell_style),
                Paragraph(fmt_v(r, de_col, "{:.2f}"), cell_style),
                Paragraph(fmt_v(r, "cfo_quality_score", "{:.2f}"), cell_style),
                Paragraph(str(r.get("capital_allocation_label", "-")), cell_style),
            ])

        comp_tbl = Table(rows, colWidths=[0.85*inch, 2.0*inch, 0.9*inch, 0.9*inch, 0.75*inch, 0.75*inch, 0.75*inch, 0.65*inch, 0.8*inch, 1.45*inch], repeatRows=1)
        comp_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CFD8DC")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
        ]))
        story.append(comp_tbl)
        doc.build(story)

    print(f"[Sector Reports] Generated {len(sectors)} sector PDFs")

if __name__ == "__main__":
    run_sector_reports()
