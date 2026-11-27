import os
import re
import pandas as pd
import numpy as np
from src.utils import load_excel, find_col, get_year_col, OUTPUT_DIR

PATTERN = re.compile(r"(\d+)\s*Years?:?\s*([\d.]+)%", re.IGNORECASE)
TARGET_FIELDS = [
    "compounded_sales_growth",
    "compounded_profit_growth",
    "stock_price_cagr",
    "roe",
]

def run_parser():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    analysis_df = load_excel("analysis.xlsx")
    ratios_df = load_excel("financial_ratios.xlsx")

    comp_col = find_col(analysis_df, ["company_id", "id", "ticker"])
    parsed_rows = []
    failure_rows = []

    for _, row in analysis_df.iterrows():
        cid = row[comp_col]
        for field in TARGET_FIELDS:
            actual_col = find_col(analysis_df, [field])
            if not actual_col:
                continue
            raw_val = row[actual_col]
            if pd.isna(raw_val) or str(raw_val).strip() == "":
                failure_rows.append({
                    "company_id": cid,
                    "metric_type": field,
                    "raw_text": str(raw_val),
                    "reason": "Empty or NaN entry",
                })
                continue

            text = str(raw_val)
            matches = PATTERN.findall(text)
            if not matches:
                failure_rows.append({
                    "company_id": cid,
                    "metric_type": field,
                    "raw_text": text,
                    "reason": "Regex mismatch",
                })
            else:
                for period_str, val_str in matches:
                    parsed_rows.append({
                        "company_id": cid,
                        "metric_type": field,
                        "period_years": int(period_str),
                        "value_pct": float(val_str),
                    })

    parsed_df = pd.DataFrame(parsed_rows)
    failures_df = pd.DataFrame(failure_rows)

    r_comp_col = find_col(ratios_df, ["company_id", "id", "ticker"])
    r_year_col = get_year_col(ratios_df)
    if r_year_col:
        ratios_df = ratios_df.sort_values([r_comp_col, r_year_col])
    latest_ratios = ratios_df.groupby(r_comp_col).last().reset_index()

    divergence_flags = []
    for _, prow in parsed_df.iterrows():
        cid = prow["company_id"]
        mtype = prow["metric_type"]
        yrs = prow["period_years"]
        pval = prow["value_pct"]

        comp_row = latest_ratios[latest_ratios[r_comp_col] == cid]
        computed_val = np.nan
        if not comp_row.empty:
            prefix = mtype.replace("compounded_", "").replace("_growth", "_cagr")
            cand_col = find_col(latest_ratios, [f"{prefix}_{yrs}", f"{mtype}_{yrs}", prefix, mtype])
            if cand_col and pd.notna(comp_row.iloc[0][cand_col]):
                computed_val = float(comp_row.iloc[0][cand_col])

        diff = abs(pval - computed_val) if pd.notna(computed_val) else np.nan
        flagged = bool(pd.notna(diff) and diff > 5.0)
        divergence_flags.append({
            "computed_value_pct": round(computed_val, 2) if pd.notna(computed_val) else None,
            "divergence_pct": round(diff, 2) if pd.notna(diff) else None,
            "manual_review_flag": flagged,
        })

    if not parsed_df.empty:
        parsed_df = pd.concat([parsed_df, pd.DataFrame(divergence_flags)], axis=1)

    parsed_df.to_csv(os.path.join(OUTPUT_DIR, "analysis_parsed.csv"), index=False)
    failures_df.to_csv(os.path.join(OUTPUT_DIR, "parse_failures.csv"), index=False)
    flagged_cnt = int(parsed_df["manual_review_flag"].sum()) if not parsed_df.empty else 0
    print(f"[NLP Parser] Parsed {len(parsed_df)} metrics | Failures: {len(failures_df)} | Flagged >5%: {flagged_cnt}")

if __name__ == "__main__":
    run_parser()
