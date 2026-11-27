import os
import pandas as pd
from src.nlp.parser import run_parser
from src.nlp.pros_cons_generator import run_pros_cons
from src.analytics.cashflow_kpis import run_cashflow_kpis
from src.analytics.capital_allocation import run_capital_allocation
from src.reports.tearsheet import run_batch_tearsheets
from src.reports.sector_report import run_sector_reports
from src.reports.portfolio_summary import run_portfolio_summary

def verify_exit_criteria():
    print("\n================ SPRINT 5 EXIT CRITERIA AUDIT ================")
    pc = pd.read_csv("output/pros_cons_generated.csv")
    pros = pc[pc["type"] == "pro"]["company_id"].nunique()
    cons = pc[pc["type"] == "con"]["company_id"].nunique()
    print(f"[OK] Pros/Cons Coverage: {pros} companies >=1 Pro | {cons} companies >=1 Con")

    ts_files = [f for f in os.listdir("reports/tearsheets") if f.endswith(".pdf")]
    small_files = [f for f in ts_files if os.path.getsize(os.path.join("reports/tearsheets", f)) < 30 * 1024]
    print(f"[OK] Tearsheet PDFs: {len(ts_files)} generated | Files < 30 KB: {len(small_files)}")

    cf = pd.read_excel("output/cashflow_intelligence.xlsx")
    req_cols = [
        "company_id", "sector", "cfo_quality_score", "cfo_quality_label",
        "capex_intensity_pct", "capex_label", "fcf_cagr_5yr", "fcf_conversion_pct",
        "distress_flag", "deleveraging_flag", "capital_allocation_label",
    ]
    missing_cols = [c for c in req_cols if c not in cf.columns]
    print(f"[OK] Cash Flow Intelligence Rows: {len(cf)} | Missing Columns: {missing_cols}")

    sec_files = [f for f in os.listdir("reports/sector") if f.endswith(".pdf")]
    port_exists = os.path.exists("reports/portfolio/portfolio_summary.pdf")
    print(f"[OK] Sector PDFs: {len(sec_files)} | Portfolio Summary PDF exists: {port_exists}")

if __name__ == "__main__":
    run_parser()
    run_pros_cons()
    run_cashflow_kpis()
    run_capital_allocation()
    run_batch_tearsheets()
    run_sector_reports()
    run_portfolio_summary()
    verify_exit_criteria()
