import os
import re
import pandas as pd

DATA_DIR = "data"
OUTPUT_DIR = "output"

def clean_cols(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [
        re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_")
        for c in df.columns
    ]
    return df

def load_excel(filename: str) -> pd.DataFrame:
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing required dataset: {path}")
    df = pd.read_excel(path)
    first_col = str(df.columns[0])
    if "nifty 100" in first_col.lower() or "unnamed:" in first_col.lower():
        df = pd.read_excel(path, skiprows=1)
    return clean_cols(df)

def _extract_ticker(row) -> str:
    nse = str(row.get("nse_profile", "") or "").strip()
    if nse and nse.lower() != "nan":
        # Extract symbol from URL like https://www.nseindia.com/get-quotes/equity?symbol=TCS or plain ticker
        m = re.search(r"symbol=([A-Za-z0-9_-]+)", nse)
        if m:
            return m.group(1).upper()
        part = nse.rstrip("/").split("/")[-1]
        if part and len(part) <= 20 and "?" not in part:
            return part.upper()
    return str(row["company_id"])

def get_master_companies() -> pd.DataFrame:
    companies = load_excel("companies.xlsx")
    if "id" in companies.columns and "company_id" not in companies.columns:
        companies.rename(columns={"id": "company_id"}, inplace=True)
    companies = companies[companies["company_id"].notna()].copy()

    sec_path = os.path.join(DATA_DIR, "sectors.xlsx")
    if os.path.exists(sec_path):
        sectors = load_excel("sectors.xlsx")
        if "company_id" in sectors.columns and "broad_sector" in sectors.columns:
            sec_map = sectors[["company_id", "broad_sector"]].drop_duplicates("company_id")
            companies = companies.merge(
                sec_map.rename(columns={"broad_sector": "sector"}),
                on="company_id",
                how="left",
            )

    if "sector" not in companies.columns:
        companies["sector"] = "General"
    companies["sector"] = companies["sector"].fillna("Unknown")
    companies["ticker"] = companies.apply(_extract_ticker, axis=1)
    return companies

def find_col(df: pd.DataFrame, candidates: list) -> str | None:
    for cand in candidates:
        for col in df.columns:
            if cand == col or cand in col:
                return col
    return None

def get_year_col(df: pd.DataFrame) -> str | None:
    return find_col(df, ["year", "fy", "period", "date"])