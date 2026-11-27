import os
import pandas as pd
import numpy as np
from src.utils import load_excel, get_master_companies, find_col, get_year_col, OUTPUT_DIR

def run_cashflow_kpis():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    companies = get_master_companies()
    pnl = load_excel("profitandloss.xlsx")
    bs = load_excel("balancesheet.xlsx")
    cf = load_excel("cashflow.xlsx")

    for df in [pnl, bs, cf]:
        ccol = find_col(df, ["company_id", "id", "ticker"])
        ycol = get_year_col(df)
        if ccol and ycol:
            df.sort_values([ccol, ycol], inplace=True)

    rows, distress_rows = [], []

    for _, crow in companies.iterrows():
        cid = crow["company_id"]
        sector = crow["sector"]

        c_pnl = pnl[pnl[find_col(pnl, ["company_id", "id", "ticker"])] == cid]
        c_bs = bs[bs[find_col(bs, ["company_id", "id", "ticker"])] == cid]
        c_cf = cf[cf[find_col(cf, ["company_id", "id", "ticker"])] == cid]

        cfo_col = find_col(c_cf, ["operating_activity", "cfo", "cash_from_operating"])
        cfi_col = find_col(c_cf, ["investing_activity", "cfi", "cash_from_investing"])
        cff_col = find_col(c_cf, ["financing_activity", "cff", "cash_from_financing"])
        pat_col = find_col(c_pnl, ["net_profit", "pat"])
        sales_col = find_col(c_pnl, ["sales", "revenue"])
        borr_col = find_col(c_bs, ["borrowings", "total_debt", "debt"])

        cfo_s = pd.to_numeric(c_cf[cfo_col], errors="coerce") if cfo_col else pd.Series(dtype=float)
        cfi_s = pd.to_numeric(c_cf[cfi_col], errors="coerce") if cfi_col else pd.Series(dtype=float)
        cff_s = pd.to_numeric(c_cf[cff_col], errors="coerce") if cff_col else pd.Series(dtype=float)
        pat_s = pd.to_numeric(c_pnl[pat_col], errors="coerce") if pat_col else pd.Series(dtype=float)
        sales_s = pd.to_numeric(c_pnl[sales_col], errors="coerce") if sales_col else pd.Series(dtype=float)
        borr_s = pd.to_numeric(c_bs[borr_col], errors="coerce") if borr_col else pd.Series(dtype=float)

        n_yrs = min(5, len(cfo_s), len(pat_s))
        if n_yrs > 0:
            cfo_5 = cfo_s.tail(n_yrs).values
            pat_5 = pat_s.tail(n_yrs).values
            valid = pat_5 != 0
            cfo_quality_score = float(np.nanmean(cfo_5[valid] / pat_5[valid])) if valid.any() else 0.0
        else:
            cfo_quality_score = 0.0

        cfo_label = "High Quality" if cfo_quality_score > 1.0 else ("Moderate" if cfo_quality_score >= 0.5 else "Accrual Risk")

        latest_cfi = float(cfi_s.dropna().iloc[-1]) if not cfi_s.dropna().empty else 0.0
        latest_sales = float(sales_s.dropna().iloc[-1]) if not sales_s.dropna().empty else 0.0
        capex_pct = (abs(latest_cfi) / latest_sales * 100.0) if latest_sales > 0 else 0.0
        capex_label = "Asset Light" if capex_pct < 3.0 else ("Moderate" if capex_pct <= 8.0 else "Capital Intensive")

        fcf_len = min(len(cfo_s), len(cfi_s))
        fcf_cagr_5yr, fcf_conv_pct = np.nan, np.nan
        latest_pat = float(pat_s.dropna().iloc[-1]) if not pat_s.dropna().empty else 0.0
        if fcf_len > 0:
            fcf_arr = cfo_s.tail(fcf_len).values - np.abs(cfi_s.tail(fcf_len).values)
            if len(fcf_arr) >= 6 and fcf_arr[-6] > 0 and fcf_arr[-1] > 0:
                fcf_cagr_5yr = ((fcf_arr[-1] / fcf_arr[-6]) ** (1.0 / 5.0) - 1.0) * 100.0
            if latest_pat != 0:
                fcf_conv_pct = (fcf_arr[-1] / latest_pat) * 100.0

        latest_cfo = float(cfo_s.dropna().iloc[-1]) if not cfo_s.dropna().empty else 0.0
        latest_cff = float(cff_s.dropna().iloc[-1]) if not cff_s.dropna().empty else 0.0
        distress_flag = bool(latest_cfo < 0 and latest_cff > 0)

        if distress_flag:
            distress_rows.append({
                "company_id": cid,
                "ticker": crow["ticker"],
                "sector": sector,
                "cfo_latest": round(latest_cfo, 2),
                "cff_latest": round(latest_cff, 2),
                "net_profit_latest": round(latest_pat, 2),
            })

        borr_clean = borr_s.dropna()
        deleveraging_flag = bool(latest_cff < 0 and len(borr_clean) >= 2 and borr_clean.iloc[-1] < borr_clean.iloc[-2])

        rows.append({
            "company_id": cid,
            "sector": sector,
            "cfo_quality_score": round(cfo_quality_score, 3),
            "cfo_quality_label": cfo_label,
            "capex_intensity_pct": round(capex_pct, 2),
            "capex_label": capex_label,
            "fcf_cagr_5yr": round(fcf_cagr_5yr, 2) if pd.notna(fcf_cagr_5yr) else None,
            "fcf_conversion_pct": round(fcf_conv_pct, 2) if pd.notna(fcf_conv_pct) else None,
            "distress_flag": distress_flag,
            "deleveraging_flag": deleveraging_flag,
            "capital_allocation_label": "Pending",
        })

    cf_df = pd.DataFrame(rows)
    cf_df.to_excel(os.path.join(OUTPUT_DIR, "cashflow_intelligence.xlsx"), index=False)
    pd.DataFrame(distress_rows).to_csv(os.path.join(OUTPUT_DIR, "distress_alerts.csv"), index=False)
    print(f"[CashFlow KPIs] Processed {len(cf_df)} companies | Distress alerts: {len(distress_rows)}")

if __name__ == "__main__":
    run_cashflow_kpis()
