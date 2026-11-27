import os
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.units import inch

from src.utils import load_excel, get_master_companies, find_col, get_year_col, OUTPUT_DIR

NAVY = colors.HexColor("#0F2537")
SLATE = colors.HexColor("#F4F6F9")
GREEN_BG = colors.HexColor("#E8F5E9")
GREEN_TXT = colors.HexColor("#1B5E20")
RED_BG = colors.HexColor("#FFEBEE")
RED_TXT = colors.HexColor("#B71C1C")
ACCENT_BLUE = colors.HexColor("#1E88E5")

def fig_to_rl_image(fig, width_in=7.2, height_in=2.25):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=width_in * inch, height=height_in * inch)

def make_rev_pat_chart(years, sales, pat):
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    x = np.arange(len(years))
    w = 0.36
    ax.bar(x - w/2, sales, width=w, label="Revenue", color="#1B365D")
    ax.bar(x + w/2, pat, width=w, label="Net Profit (PAT)", color="#2E8B57")
    ax.set_xticks(x)
    ax.set_xticklabels([str(y)[-4:] for y in years], fontsize=8)
    ax.set_title("10-Year Revenue & Net Profit Trend", fontsize=10, fontweight="bold", color="#0F2537")
    ax.legend(fontsize=8, frameon=False)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return fig_to_rl_image(fig, 7.2, 2.25)

def make_roe_roce_chart(years, roe, roce):
    fig, ax1 = plt.subplots(figsize=(7.2, 2.3))
    x = np.arange(len(years))
    l1 = ax1.plot(x, roe, marker="o", color="#1E88E5", linewidth=2, label="ROE (%)")
    ax1.set_ylabel("ROE (%)", color="#1E88E5", fontsize=8)
    ax1.tick_params(axis="y", labelcolor="#1E88E5", labelsize=8)
    ax1.set_xticks(x)
    ax1.set_xticklabels([str(y)[-4:] for y in years], fontsize=8)

    ax2 = ax1.twinx()
    l2 = ax2.plot(x, roce, marker="s", color="#E65100", linewidth=2, linestyle="--", label="ROCE (%)")
    ax2.set_ylabel("ROCE (%)", color="#E65100", fontsize=8)
    ax2.tick_params(axis="y", labelcolor="#E65100", labelsize=8)

    lines = l1 + l2
    ax1.legend(lines, [l.get_label() for l in lines], loc="upper left", fontsize=8, frameon=False)
    ax1.set_title("ROE & ROCE Dual-Axis Trajectory", fontsize=10, fontweight="bold", color="#0F2537")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)
    return fig_to_rl_image(fig, 7.2, 2.25)

def make_bs_stacked_chart(years, equity, borrowings, other_liab):
    fig, ax = plt.subplots(figsize=(3.5, 2.3))
    x = np.arange(len(years))
    ax.bar(x, equity, label="Equity", color="#1B365D")
    ax.bar(x, borrowings, bottom=equity, label="Borrowings", color="#D9534F")
    ax.bar(x, other_liab, bottom=np.array(equity) + np.array(borrowings), label="Other Liab.", color="#90A4AE")
    ax.set_xticks(x)
    ax.set_xticklabels([str(y)[-2:] for y in years], fontsize=7)
    ax.set_title("Balance Sheet Composition", fontsize=9, fontweight="bold", color="#0F2537")
    ax.legend(fontsize=7, frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return fig_to_rl_image(fig, 3.5, 2.25)

def make_cf_waterfall_chart(cfo, cfi, cff):
    net_cf = cfo + cfi + cff
    fig, ax = plt.subplots(figsize=(3.5, 2.3))
    labels = ["CFO", "CFI", "CFF", "Net CF"]
    vals = [cfo, cfi, cff, net_cf]
    bottoms = [0, cfo, cfo + cfi, 0]
    bar_colors = ["#2E8B57" if v >= 0 else "#C62828" for v in vals]
    bar_colors[-1] = "#0F2537"

    for i in range(4):
        ax.bar(labels[i], vals[i], bottom=bottoms[i], color=bar_colors[i], width=0.5)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title("Latest Cash Flow Waterfall", fontsize=9, fontweight="bold", color="#0F2537")
    ax.tick_params(labelsize=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return fig_to_rl_image(fig, 3.5, 2.25)

def build_company_tearsheet(crow, datasets, out_path):
    cid = crow["company_id"]
    ticker = str(crow["ticker"])
    cname = str(crow["company_name"])
    sector = str(crow["sector"])

    pnl, bs, cf, ratios, pros_cons, cf_intel = datasets
    c_pnl = pnl[pnl[find_col(pnl, ["company_id", "id", "ticker"])] == cid].tail(10)
    c_bs = bs[bs[find_col(bs, ["company_id", "id", "ticker"])] == cid].tail(10)
    c_cf = cf[cf[find_col(cf, ["company_id", "id", "ticker"])] == cid].tail(10)
    c_rat = ratios[ratios[find_col(ratios, ["company_id", "id", "ticker"])] == cid].tail(10)

    if len(c_pnl) < 3:
        return False, f"Insufficient history ({len(c_pnl)} years < 3)"

    hdr_style = ParagraphStyle("Hdr", fontSize=15, textColor=colors.white, fontName="Helvetica-Bold", leading=18)
    sub_hdr_style = ParagraphStyle("SubHdr", fontSize=9, textColor=colors.HexColor("#CFD8DC"), leading=12)
    kpi_lbl = ParagraphStyle("KpiLbl", fontSize=8, textColor=colors.HexColor("#546E7A"), leading=10)
    kpi_val = ParagraphStyle("KpiVal", fontSize=12, textColor=NAVY, fontName="Helvetica-Bold", leading=15)
    pro_style = ParagraphStyle("ProWrap", fontSize=8.5, textColor=GREEN_TXT, leading=11, wordWrap="CJK")
    con_style = ParagraphStyle("ConWrap", fontSize=8.5, textColor=RED_TXT, leading=11, wordWrap="CJK")

    doc = SimpleDocTemplate(out_path, pagesize=A4, leftMargin=28, rightMargin=28, topMargin=24, bottomMargin=24)
    story = []

    header_tbl = Table(
        [[Paragraph(f"{cname} ({ticker})", hdr_style), Paragraph(f"Sector: {sector}<br/>Company ID: {cid}", sub_hdr_style)]],
        colWidths=[5.0 * inch, 2.3 * inch]
    )
    header_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(header_tbl)
    story.append(Spacer(1, 10))

    def last_val(df, cands, fmt="{:.2f}"):
        col = find_col(df, cands)
        if not col or df[col].dropna().empty:
            return "N/A"
        return fmt.format(float(df[col].dropna().iloc[-1]))

    kpis = [
        ("Latest Revenue", last_val(c_pnl, ["sales", "revenue"], "{:,.0f}")),
        ("Latest Net Profit", last_val(c_pnl, ["net_profit", "pat"], "{:,.0f}")),
        ("ROE (%)", last_val(c_rat, ["roe"], "{:.1f}%")),
        ("ROCE (%)", last_val(c_rat, ["roce"], "{:.1f}%")),
        ("Debt / Equity", last_val(c_rat, ["debt_to_equity", "d_e"], "{:.2f}x")),
        ("OPM (%)", last_val(c_pnl, ["opm", "operating_margin"], "{:.1f}%")),
    ]
    tile_cells = []
    for r_idx in range(2):
        row_cells = []
        for c_idx in range(3):
            lbl, val = kpis[r_idx * 3 + c_idx]
            row_cells.append([Paragraph(lbl, kpi_lbl), Paragraph(val, kpi_val)])
        tile_cells.append(row_cells)

    kpi_tbl = Table(tile_cells, colWidths=[2.35 * inch] * 3)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SLATE),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CFD8DC")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CFD8DC")),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 10))

    ycol = get_year_col(c_pnl)
    years = c_pnl[ycol].tolist() if ycol else list(range(1, len(c_pnl) + 1))
    sales_arr = pd.to_numeric(c_pnl[find_col(c_pnl, ["sales", "revenue"])], errors="coerce").fillna(0).tolist()
    pat_arr = pd.to_numeric(c_pnl[find_col(c_pnl, ["net_profit", "pat"])], errors="coerce").fillna(0).tolist()
    story.append(make_rev_pat_chart(years, sales_arr, pat_arr))
    story.append(Spacer(1, 8))

    r_ycol = get_year_col(c_rat)
    r_years = c_rat[r_ycol].tolist() if r_ycol else years
    roe_col, roce_col = find_col(c_rat, ["roe"]), find_col(c_rat, ["roce"])
    roe_arr = pd.to_numeric(c_rat[roe_col], errors="coerce").fillna(0).tolist() if roe_col else [0] * len(r_years)
    roce_arr = pd.to_numeric(c_rat[roce_col], errors="coerce").fillna(0).tolist() if roce_col else [0] * len(r_years)
    story.append(make_roe_roce_chart(r_years, roe_arr, roce_arr))
    story.append(PageBreak())

    # PAGE 2
    ci_row = cf_intel[cf_intel["company_id"] == cid]
    alloc_label = ci_row.iloc[0]["capital_allocation_label"] if not ci_row.empty else "Unclassified"
    cfo_qual = ci_row.iloc[0]["cfo_quality_label"] if not ci_row.empty else "N/A"
    capex_lbl = ci_row.iloc[0]["capex_label"] if not ci_row.empty else "N/A"

    badge_tbl = Table(
        [[
            Paragraph(f"<b>Capital Allocation Pattern:</b> {alloc_label}", ParagraphStyle("B1", fontSize=10, textColor=colors.white)),
            Paragraph(f"<b>CFO Quality:</b> {cfo_qual} | <b>CapEx:</b> {capex_lbl}", ParagraphStyle("B2", fontSize=9, textColor=colors.white)),
        ]],
        colWidths=[3.8 * inch, 3.5 * inch]
    )
    badge_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ACCENT_BLUE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(badge_tbl)
    story.append(Spacer(1, 10))

    bs_ycol = get_year_col(c_bs)
    bs_years = c_bs[bs_ycol].tolist() if bs_ycol else years
    eq_col = find_col(c_bs, ["equity", "share_capital", "reserves"])
    bo_col = find_col(c_bs, ["borrowings", "debt"])
    tl_col = find_col(c_bs, ["total_liabilities", "total_assets"])

    eq_arr = pd.to_numeric(c_bs[eq_col], errors="coerce").fillna(0).values if eq_col else np.zeros(len(bs_years))
    bo_arr = pd.to_numeric(c_bs[bo_col], errors="coerce").fillna(0).values if bo_col else np.zeros(len(bs_years))
    tl_arr = pd.to_numeric(c_bs[tl_col], errors="coerce").fillna(0).values if tl_col else (eq_arr + bo_arr)
    oth_arr = np.maximum(tl_arr - eq_arr - bo_arr, 0)

    cfo_val = float(pd.to_numeric(c_cf[find_col(c_cf, ["operating_activity", "cfo"])], errors="coerce").dropna().iloc[-1]) if not c_cf.empty else 0.0
    cfi_val = float(pd.to_numeric(c_cf[find_col(c_cf, ["investing_activity", "cfi"])], errors="coerce").dropna().iloc[-1]) if not c_cf.empty else 0.0
    cff_val = float(pd.to_numeric(c_cf[find_col(c_cf, ["financing_activity", "cff"])], errors="coerce").dropna().iloc[-1]) if not c_cf.empty else 0.0

    charts_tbl = Table(
        [[make_bs_stacked_chart(bs_years, eq_arr, bo_arr, oth_arr), make_cf_waterfall_chart(cfo_val, cfi_val, cff_val)]],
        colWidths=[3.65 * inch, 3.65 * inch]
    )
    story.append(charts_tbl)
    story.append(Spacer(1, 12))

    c_pc = pros_cons[pros_cons["company_id"] == cid]
    pro_items = c_pc[c_pc["type"] == "pro"]
    con_items = c_pc[c_pc["type"] == "con"]

    pc_rows = [[
        Paragraph("<b>STRENGTHS (AUTO-GENERATED PROS)</b>", ParagraphStyle("PH", fontSize=9.5, textColor=GREEN_TXT)),
        Paragraph("<b>RISKS & CONCERNS (AUTO-GENERATED CONS)</b>", ParagraphStyle("CH", fontSize=9.5, textColor=RED_TXT)),
    ]]
    pro_bullets = "<br/><br/>".join([f"• {r['text']} <i>({r['confidence_pct']:.0f}%)</i>" for _, r in pro_items.iterrows()]) or "• None flagged"
    con_bullets = "<br/><br/>".join([f"• {r['text']} <i>({r['confidence_pct']:.0f}%)</i>" for _, r in con_items.iterrows()]) or "• None flagged"
    pc_rows.append([Paragraph(pro_bullets, pro_style), Paragraph(con_bullets, con_style)])

    pc_tbl = Table(pc_rows, colWidths=[3.6 * inch, 3.6 * inch])
    pc_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), GREEN_BG),
        ("BACKGROUND", (1, 0), (1, -1), RED_BG),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#B0BEC5")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B0BEC5")),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
    ]))
    story.append(pc_tbl)
    doc.build(story)
    return True, "OK"

def run_batch_tearsheets():
    os.makedirs("reports/tearsheets", exist_ok=True)
    companies = get_master_companies()
    datasets = (
        load_excel("profitandloss.xlsx"),
        load_excel("balancesheet.xlsx"),
        load_excel("cashflow.xlsx"),
        load_excel("financial_ratios.xlsx"),
        pd.read_csv(os.path.join(OUTPUT_DIR, "pros_cons_generated.csv")),
        pd.read_excel(os.path.join(OUTPUT_DIR, "cashflow_intelligence.xlsx")),
    )

    skipped, generated = [], 0
    for _, crow in companies.iterrows():
        ticker = str(crow["ticker"]).replace("/", "_")
        out_path = os.path.join("reports/tearsheets", f"{ticker}_tearsheet.pdf")
        ok, reason = build_company_tearsheet(crow, datasets, out_path)
        if ok:
            generated += 1
        else:
            skipped.append({"company_id": crow["company_id"], "ticker": ticker, "reason": reason})

    pd.DataFrame(skipped).to_csv(os.path.join(OUTPUT_DIR, "skipped_tearsheets.csv"), index=False)
    print(f"[Tearsheets] Generated {generated} PDFs | Skipped: {len(skipped)}")

if __name__ == "__main__":
    run_batch_tearsheets()
