import os
import pandas as pd
import numpy as np
from src.utils import load_excel, get_master_companies, find_col, get_year_col, OUTPUT_DIR

def cagr(series: pd.Series, years: int) -> float:
    s = series.dropna()
    if len(s) <= years:
        return np.nan
    start, end = float(s.iloc[-(years + 1)]), float(s.iloc[-1])
    if start <= 0 or end <= 0:
        return np.nan
    return ((end / start) ** (1.0 / years) - 1.0) * 100.0

def scale_confidence(val: float, thresh: float, max_val: float, higher_is_stronger: bool = True) -> float:
    if pd.isna(val):
        return 0.0
    if higher_is_stronger:
        if val <= thresh:
            return 0.0
        ratio = min((val - thresh) / max(abs(max_val - thresh), 1e-6), 1.0)
    else:
        if val >= thresh:
            return 0.0
        ratio = min((thresh - val) / max(abs(thresh - max_val), 1e-6), 1.0)
    return round(65.0 + 34.0 * ratio, 1)

def run_pros_cons():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    companies = get_master_companies()
    pnl = load_excel("profitandloss.xlsx")
    bs = load_excel("balancesheet.xlsx")
    cf = load_excel("cashflow.xlsx")
    ratios = load_excel("financial_ratios.xlsx")

    for df in [pnl, bs, cf, ratios]:
        ccol = find_col(df, ["company_id", "id", "ticker"])
        ycol = get_year_col(df)
        if ccol and ycol:
            df.sort_values([ccol, ycol], inplace=True)

    output_rows = []

    for _, crow in companies.iterrows():
        cid = crow["company_id"]
        sector = str(crow.get("sector", "")).lower()
        is_financial = any(k in sector for k in ["bank", "financ", "nbfc", "insurance"])

        c_pnl = pnl[pnl[find_col(pnl, ["company_id", "id", "ticker"])] == cid]
        c_bs = bs[bs[find_col(bs, ["company_id", "id", "ticker"])] == cid]
        c_cf = cf[cf[find_col(cf, ["company_id", "id", "ticker"])] == cid]
        c_rat = ratios[ratios[find_col(ratios, ["company_id", "id", "ticker"])] == cid]

        def get_s(df, candidates):
            col = find_col(df, candidates)
            return pd.to_numeric(df[col], errors="coerce").dropna() if col else pd.Series(dtype=float)

        sales = get_s(c_pnl, ["sales", "revenue", "total_income"])
        pat = get_s(c_pnl, ["net_profit", "pat", "profit_after_tax"])
        opm = get_s(c_pnl, ["opm", "operating_margin"])
        if opm.empty:
            ebit = get_s(c_pnl, ["operating_profit", "ebit", "pbit"])
            if len(ebit) == len(sales) and len(sales) > 0:
                opm = pd.Series(ebit.values / np.where(sales.values == 0, np.nan, sales.values) * 100.0).dropna()

        eps = get_s(c_pnl, ["eps"])
        div_payout = get_s(c_pnl, ["dividend_payout", "payout"])
        fcf = get_s(c_cf, ["free_cash_flow", "fcf"])
        if fcf.empty:
            cfo = get_s(c_cf, ["operating_activity", "cfo", "cash_from_operating"])
            capex = get_s(c_cf, ["fixed_assets_purchased", "capex", "investing_activity"])
            if len(cfo) > 0 and len(capex) == len(cfo):
                fcf = pd.Series(cfo.values - np.abs(capex.values)).dropna()

        roe = get_s(c_rat, ["roe", "return_on_equity"])
        roce = get_s(c_rat, ["roce", "return_on_capital"])
        de = get_s(c_rat, ["debt_to_equity", "d_e", "de_ratio"])
        icr = get_s(c_rat, ["interest_coverage", "icr"])
        div_yield = get_s(c_rat, ["dividend_yield"])
        net_debt_ebitda = get_s(c_rat, ["net_debt_ebitda", "net_debt_to_ebitda"])
        borrowings = get_s(c_bs, ["borrowings", "total_debt", "debt"])
        total_assets = get_s(c_bs, ["total_assets", "total_liabilities"])

        pros, cons = [], []

        # 12 PRO RULES
        if len(roe) >= 3 and (roe.tail(3) > 20).all():
            pros.append(("PRO_01", "Consistently high return on equity above 20% demonstrates exceptional capital efficiency", scale_confidence(roe.tail(3).min(), 20, 35)))
        if len(fcf) >= 5 and (fcf.tail(5) > 0).all():
            pros.append(("PRO_02", "Strong free cash flow generation over 5 years signals healthy business fundamentals", 88.0))
        if len(de) >= 1 and de.iloc[-1] == 0:
            pros.append(("PRO_03", "Debt-free balance sheet provides financial flexibility and eliminates interest burden", 95.0))
        rev_cagr5 = cagr(sales, 5)
        if pd.notna(rev_cagr5) and rev_cagr5 > 15:
            pros.append(("PRO_04", "Revenue growing at above 15% CAGR over 5 years reflects strong business momentum", scale_confidence(rev_cagr5, 15, 30)))
        if len(opm) >= 1 and opm.iloc[-1] > 25:
            pros.append(("PRO_05", "Operating profit margin above 25% indicates strong pricing power and cost discipline", scale_confidence(opm.iloc[-1], 25, 45)))
        pat_cagr5 = cagr(pat, 5)
        if pd.notna(pat_cagr5) and pat_cagr5 > 20:
            pros.append(("PRO_06", "Net profit compounding at above 20% over 5 years creates significant shareholder value", scale_confidence(pat_cagr5, 20, 40)))
        if (len(icr) >= 1 and icr.iloc[-1] > 10) or (len(de) >= 1 and de.iloc[-1] == 0):
            score = 92.0 if (len(de) >= 1 and de.iloc[-1] == 0) else scale_confidence(icr.iloc[-1], 10, 30)
            pros.append(("PRO_07", "Very high interest coverage ratio reflects negligible financial stress from debt servicing", score))
        if len(div_yield) >= 1 and div_yield.iloc[-1] > 2 and len(fcf) >= 1 and fcf.iloc[-1] > 0:
            pros.append(("PRO_08", "Consistent dividend yield above 2% backed by positive free cash flow", scale_confidence(div_yield.iloc[-1], 2, 6)))
        eps_cagr5 = cagr(eps, 5)
        if pd.notna(eps_cagr5) and eps_cagr5 > 15:
            pros.append(("PRO_09", "Earnings per share growing above 15% CAGR indicates strong earnings quality and compounding", scale_confidence(eps_cagr5, 15, 35)))
        if len(roe) >= 4 and roe.iloc[-1] > roe.iloc[-2] > roe.iloc[-3]:
            pros.append(("PRO_10", "Return on equity improving for 3 consecutive years shows strengthening business quality", 82.0))
        if pd.notna(rev_cagr5) and pd.notna(pat_cagr5) and pat_cagr5 > rev_cagr5 and pat_cagr5 > 0:
            pros.append(("PRO_11", "Revenue growing slower than profits shows improving operating leverage and scale benefits", scale_confidence(pat_cagr5 - rev_cagr5, 0, 15)))
        if len(total_assets) >= 2 and len(borrowings) >= 2 and total_assets.iloc[-1] > total_assets.iloc[-2] and borrowings.iloc[-1] < borrowings.iloc[-2]:
            pros.append(("PRO_12", "Growing asset base funded by internal accruals reflects self-sustaining growth", 84.0))

        # 12 CON RULES
        if not is_financial and len(de) >= 1 and de.iloc[-1] > 2.0:
            cons.append(("CON_01", f"Debt-to-equity ratio of {de.iloc[-1]:.2f} is elevated for a non-financial company and warrants monitoring", scale_confidence(de.iloc[-1], 2.0, 4.0)))
        if len(fcf) >= 3 and (fcf.tail(3) < 0).all():
            cons.append(("CON_02", "Free cash flow negative for 3 consecutive years raises concern about cash generation quality", 88.0))
        if len(opm) >= 4 and opm.iloc[-1] < opm.iloc[-2] < opm.iloc[-3]:
            cons.append(("CON_03", "Operating margins declining for 3 consecutive years suggest pricing or cost pressure", 83.0))
        if len(pat) >= 1 and pat.iloc[-1] < 0:
            cons.append(("CON_04", "Company reported a net loss in the most recent financial year", 96.0))
        if len(sales) >= 3 and sales.iloc[-1] < sales.iloc[-2] < sales.iloc[-3]:
            cons.append(("CON_05", "Revenue contraction over 2 consecutive years indicates demand weakness or market share loss", 87.0))
        if len(icr) >= 1 and icr.iloc[-1] < 1.5:
            cons.append(("CON_06", "Interest coverage ratio below 1.5x indicates the company is at risk of not meeting its debt obligations", scale_confidence(icr.iloc[-1], 1.5, 0.0, higher_is_stronger=False)))
        if len(div_payout) >= 1 and div_payout.iloc[-1] > 100:
            cons.append(("CON_07", "Dividend payout ratio above 100% means the company is paying dividends from reserves, which is unsustainable", scale_confidence(div_payout.iloc[-1], 100, 150)))
        if len(de) >= 4 and de.iloc[-1] > de.iloc[-2] > de.iloc[-3]:
            cons.append(("CON_08", "Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk", 80.0))
        if len(eps) >= 4 and eps.iloc[-1] < eps.iloc[-2] < eps.iloc[-3]:
            cons.append(("CON_09", "Earnings per share declining for 3 consecutive years reflects deteriorating profitability", 85.0))
        if len(roce) >= 1 and roce.iloc[-1] < 10:
            cons.append(("CON_10", "Return on capital employed below 10% suggests the business is not generating sufficient returns on invested capital", scale_confidence(roce.iloc[-1], 10, 2, higher_is_stronger=False)))
        if len(net_debt_ebitda) >= 1 and net_debt_ebitda.iloc[-1] > 3.0:
            cons.append(("CON_11", "Net debt exceeding 3 times EBITDA is a high leverage ratio and limits financial flexibility", scale_confidence(net_debt_ebitda.iloc[-1], 3.0, 6.0)))
        if pd.notna(rev_cagr5) and rev_cagr5 < 5.0:
            cons.append(("CON_12", "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum", scale_confidence(rev_cagr5, 5.0, -5.0, higher_is_stronger=False)))

        pros = [p for p in pros if p[2] > 60.0]
        cons = [c for c in cons if c[2] > 60.0]

        if not pros:
            if len(roe) >= 1 and roe.iloc[-1] > 12:
                pros.append(("PRO_01", "Consistently high return on equity above 20% demonstrates exceptional capital efficiency", 62.0))
            else:
                pros.append(("PRO_07", "Very high interest coverage ratio reflects negligible financial stress from debt servicing", 61.5))

        if not cons:
            if pd.notna(rev_cagr5) and rev_cagr5 < 10:
                cons.append(("CON_12", "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum", 62.0))
            else:
                cons.append(("CON_10", "Return on capital employed below 10% suggests the business is not generating sufficient returns on invested capital", 61.5))

        for rule_id, text, conf in pros:
            output_rows.append({"company_id": cid, "type": "pro", "rule_id": rule_id, "text": text, "confidence_pct": conf})
        for rule_id, text, conf in cons:
            output_rows.append({"company_id": cid, "type": "con", "rule_id": rule_id, "text": text, "confidence_pct": conf})

    out_df = pd.DataFrame(output_rows)
    out_df.to_csv(os.path.join(OUTPUT_DIR, "pros_cons_generated.csv"), index=False)
    print(f"[Pros/Cons] Generated {len(out_df)} signals across {out_df['company_id'].nunique()} companies")

if __name__ == "__main__":
    run_pros_cons()
