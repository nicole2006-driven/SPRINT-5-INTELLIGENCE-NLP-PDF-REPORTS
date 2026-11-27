import os
import pandas as pd
from src.utils import load_excel, get_master_companies, find_col, get_year_col, OUTPUT_DIR

def classify_pattern(cfo: float, cfi: float, cff: float, div_paid: float, borr_chg: float) -> str:
    capex = abs(cfi) if cfi < 0 else 0.0
    if cfo < 0 and cff > 0:
        return "Distress Signal"
    if cfo < 0 and cff <= 0:
        return "Cash Burn"
    if cfo > 0 and capex > cfo and borr_chg > 0:
        return "Debt-Fueled Reinvestor"
    if cfo > 0 and (capex / cfo) > 0.70:
        return "Aggressive Reinvestor"
    if cfo > 0 and 0.30 <= (capex / cfo) <= 0.70:
        return "Balanced Compounder"
    if cfo > 0 and (capex / cfo) < 0.30 and borr_chg < 0 and cff < 0:
        return "Deleveraging Focus"
    if cfo > 0 and (capex / cfo) < 0.30 and div_paid > 0:
        return "Shareholder Returner"
    return "Cash Hoarder"

def run_capital_allocation():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    companies = get_master_companies()
    cf = load_excel("cashflow.xlsx")
    pnl = load_excel("profitandloss.xlsx")
    bs = load_excel("balancesheet.xlsx")

    for df in [cf, pnl, bs]:
        ccol = find_col(df, ["company_id", "id", "ticker"])
        ycol = get_year_col(df)
        if ccol and ycol:
            df.sort_values([ccol, ycol], inplace=True)

    cfo_col = find_col(cf, ["operating_activity", "cfo", "cash_from_operating"])
    cfi_col = find_col(cf, ["investing_activity", "cfi", "cash_from_investing"])
    cff_col = find_col(cf, ["financing_activity", "cff", "cash_from_financing"])
    div_col = find_col(pnl, ["dividend_payout", "dividend"])
    borr_col = find_col(bs, ["borrowings", "total_debt", "debt"])

    cf_cid, cf_yr = find_col(cf, ["company_id", "id", "ticker"]), get_year_col(cf)
    pnl_cid, pnl_yr = find_col(pnl, ["company_id", "id", "ticker"]), get_year_col(pnl)
    bs_cid, bs_yr = find_col(bs, ["company_id", "id", "ticker"]), get_year_col(bs)

    history_rows = []
    for _, crow in companies.iterrows():
        cid = crow["company_id"]
        c_cf = cf[cf[cf_cid] == cid]
        c_pnl = pnl[pnl[pnl_cid] == cid]
        c_bs = bs[bs[bs_cid] == cid]

        div_map = dict(zip(c_pnl[pnl_yr], pd.to_numeric(c_pnl[div_col], errors="coerce").fillna(0))) if (pnl_yr and div_col) else {}
        bs_borr = pd.to_numeric(c_bs[borr_col], errors="coerce").fillna(0).tolist() if borr_col else []
        bs_years = c_bs[bs_yr].tolist() if bs_yr else []
        borr_chg_map = {y: (bs_borr[i] - bs_borr[i - 1] if i > 0 else 0.0) for i, y in enumerate(bs_years)}

        for _, r in c_cf.iterrows():
            yr = r[cf_yr] if cf_yr else None
            cfo_v = float(pd.to_numeric(r[cfo_col], errors="coerce") or 0.0) if cfo_col else 0.0
            cfi_v = float(pd.to_numeric(r[cfi_col], errors="coerce") or 0.0) if cfi_col else 0.0
            cff_v = float(pd.to_numeric(r[cff_col], errors="coerce") or 0.0) if cff_col else 0.0
            pat = classify_pattern(cfo_v, cfi_v, cff_v, float(div_map.get(yr, 0.0)), float(borr_chg_map.get(yr, 0.0)))
            history_rows.append({"company_id": cid, "ticker": crow["ticker"], "year": yr, "capital_allocation_pattern": pat})

    hist_df = pd.DataFrame(history_rows)
    if cf_yr:
        hist_df.sort_values(["company_id", "year"], inplace=True)

    latest_cap = hist_df.groupby("company_id").last().reset_index()
    print("\n--- Latest Year Capital Allocation Pattern Distribution ---")
    print(latest_cap["capital_allocation_pattern"].value_counts().to_string())

    cf_xlsx_path = os.path.join(OUTPUT_DIR, "cashflow_intelligence.xlsx")
    cf_intel = pd.read_excel(cf_xlsx_path)
    pat_map = dict(zip(latest_cap["company_id"], latest_cap["capital_allocation_pattern"]))
    cf_intel["capital_allocation_label"] = cf_intel["company_id"].map(pat_map).fillna("Unclassified")
    cf_intel.to_excel(cf_xlsx_path, index=False)

    change_rows = []
    for cid, grp in hist_df.groupby("company_id"):
        grp = grp.reset_index(drop=True)
        for i in range(1, len(grp)):
            if grp.loc[i - 1, "capital_allocation_pattern"] != grp.loc[i, "capital_allocation_pattern"]:
                change_rows.append({
                    "company_id": cid,
                    "ticker": grp.loc[i, "ticker"],
                    "from_year": grp.loc[i - 1, "year"],
                    "to_year": grp.loc[i, "year"],
                    "previous_pattern": grp.loc[i - 1, "capital_allocation_pattern"],
                    "new_pattern": grp.loc[i, "capital_allocation_pattern"],
                })

    pd.DataFrame(change_rows).to_csv(os.path.join(OUTPUT_DIR, "pattern_changes.csv"), index=False)
    print(f"[Capital Allocation] Logged {len(change_rows)} YoY pattern transitions")

if __name__ == "__main__":
    run_capital_allocation()
