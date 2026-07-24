"""
Data Cleaning & Reporting Automation
-------------------------------------
Reads a raw (messy) sales CSV, cleans it, and automatically generates:
  1. A cleaned CSV file
  2. A cleaning log (what was fixed and how many rows were affected)
  3. Visual summary charts (PNG)
  4. A single self-contained HTML report combining stats + charts

Run: python3 clean_and_report.py
"""
import base64
import io
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RAW_PATH = "/home/claude/raw_sales_data.csv"
CLEAN_PATH = "/home/claude/outputs/cleaned_sales_data.csv"
REPORT_PATH = "/home/claude/outputs/data_cleaning_report.html"
LOG_PATH = "/home/claude/outputs/cleaning_log.txt"

log_lines = []


def log(msg):
    print(msg)
    log_lines.append(msg)


def fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=130)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


# ---------------------------------------------------------------------------
# 1. LOAD
# ---------------------------------------------------------------------------
log("=" * 70)
log(f"DATA CLEANING RUN — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
log("=" * 70)

df_raw = pd.read_csv(RAW_PATH)
n_rows_before = len(df_raw)
log(f"\n[LOAD] Loaded raw file: {RAW_PATH}")
log(f"[LOAD] Initial shape: {df_raw.shape[0]} rows x {df_raw.shape[1]} columns")

missing_before = df_raw.isna().sum()
dupes_full_before = df_raw.duplicated().sum()
log(f"[LOAD] Missing values per column:\n{missing_before.to_string()}")
log(f"[LOAD] Fully duplicated rows: {dupes_full_before}")

df = df_raw.copy()

# ---------------------------------------------------------------------------
# 2. FIX INCONSISTENT TEXT (Category)
# ---------------------------------------------------------------------------
df["Category"] = df["Category"].astype(str).str.strip().str.lower()
category_map = {
    "electronics": "Electronics", "electronic": "Electronics",
    "groceries": "Groceries", "grocery": "Groceries",
    "clothing": "Clothing", "cloths": "Clothing",
    "furniture": "Furniture", "furnitures": "Furniture",
    "stationery": "Stationery", "stationary": "Stationery",
}
df["Category"] = df["Category"].map(category_map).fillna(df["Category"].str.title())
log(f"\n[STANDARDIZE] Category values normalized to {sorted(df['Category'].unique())}")

# ---------------------------------------------------------------------------
# 3. FIX INCONSISTENT DATE FORMATS
# ---------------------------------------------------------------------------
def parse_any_date(val):
    val = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y", "%d-%b-%Y"):
        try:
            return pd.to_datetime(val, format=fmt)
        except ValueError:
            continue
    return pd.NaT

df["Date"] = df["Date"].apply(parse_any_date)
bad_dates = df["Date"].isna().sum()
log(f"[STANDARDIZE] Dates parsed to a single YYYY-MM-DD format. Unparseable dates: {bad_dates}")

# ---------------------------------------------------------------------------
# 4. REMOVE DUPLICATES
# ---------------------------------------------------------------------------
exact_dupes = df.duplicated().sum()
df = df.drop_duplicates()
log(f"\n[DEDUPE] Removed {exact_dupes} fully duplicated rows.")

id_dupes = df.duplicated(subset=["OrderID"]).sum()
if id_dupes:
    df = df.drop_duplicates(subset=["OrderID"], keep="first")
    log(f"[DEDUPE] Removed {id_dupes} additional rows with duplicate OrderID (kept first occurrence).")

# ---------------------------------------------------------------------------
# 5. HANDLE MISSING VALUES
# ---------------------------------------------------------------------------
missing_region = df["Region"].isna().sum()
df["Region"] = df["Region"].fillna("Unknown")
log(f"\n[MISSING] Region: {missing_region} missing values filled with 'Unknown'.")

missing_qty = df["Quantity"].isna().sum()
median_qty = df["Quantity"].median()
df["Quantity"] = df["Quantity"].fillna(median_qty)
log(f"[MISSING] Quantity: {missing_qty} missing values filled with column median ({median_qty}).")

missing_price = df["Price"].isna().sum()
median_price_by_cat = df.groupby("Category")["Price"].transform("median")
df["Price"] = df["Price"].fillna(median_price_by_cat)
df["Price"] = df["Price"].fillna(df["Price"].median())
log(f"[MISSING] Price: {missing_price} missing values filled with category median price.")

# Recompute TotalSales now that Quantity/Price are complete
df["TotalSales"] = (df["Quantity"] * df["Price"]).round(2)

missing_dates = df["Date"].isna().sum()
if missing_dates:
    df = df.dropna(subset=["Date"])
    log(f"[MISSING] Dropped {missing_dates} rows with unparseable/missing Date (cannot be safely imputed).")

# ---------------------------------------------------------------------------
# 6. FINAL VALIDATION
# ---------------------------------------------------------------------------
n_rows_after = len(df)
missing_after = df.isna().sum()
log(f"\n[VALIDATE] Final shape: {df.shape[0]} rows x {df.shape[1]} columns")
log(f"[VALIDATE] Remaining missing values:\n{missing_after.to_string()}")
log(f"[VALIDATE] Rows removed overall: {n_rows_before - n_rows_after} "
    f"({(n_rows_before - n_rows_after)/n_rows_before:.1%})")

import os
os.makedirs("/home/claude/outputs", exist_ok=True)
df.to_csv(CLEAN_PATH, index=False)
log(f"\n[SAVE] Cleaned data written to {CLEAN_PATH}")

with open(LOG_PATH, "w") as f:
    f.write("\n".join(log_lines))

# ---------------------------------------------------------------------------
# 7. VISUAL SUMMARIES
# ---------------------------------------------------------------------------
plt.style.use("seaborn-v0_8-whitegrid")
charts = {}

# Chart 1: Missing values before vs after
fig, ax = plt.subplots(figsize=(6, 4))
cols = missing_before.index
before_vals = missing_before.values
after_vals = [missing_after.get(c, 0) for c in cols]
x = np.arange(len(cols))
ax.bar(x - 0.2, before_vals, width=0.4, label="Before", color="#e07856")
ax.bar(x + 0.2, after_vals, width=0.4, label="After", color="#4c8bf5")
ax.set_xticks(x)
ax.set_xticklabels(cols, rotation=30, ha="right")
ax.set_ylabel("Missing value count")
ax.set_title("Missing Values: Before vs After Cleaning")
ax.legend()
charts["missing"] = fig_to_base64(fig)

# Chart 2: Row count before vs after (dupes/invalid removed)
fig, ax = plt.subplots(figsize=(5, 4))
ax.bar(["Raw rows", "Cleaned rows"], [n_rows_before, n_rows_after], color=["#e07856", "#4c8bf5"])
ax.set_title("Row Count: Raw vs Cleaned")
for i, v in enumerate([n_rows_before, n_rows_after]):
    ax.text(i, v + 3, str(v), ha="center", fontweight="bold")
charts["rows"] = fig_to_base64(fig)

# Chart 3: Sales by category
fig, ax = plt.subplots(figsize=(6, 4))
cat_sales = df.groupby("Category")["TotalSales"].sum().sort_values(ascending=False)
ax.bar(cat_sales.index, cat_sales.values, color="#4c8bf5")
ax.set_ylabel("Total Sales")
ax.set_title("Total Sales by Category")
plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
charts["category"] = fig_to_base64(fig)

# Chart 4: Sales by region
fig, ax = plt.subplots(figsize=(5, 5))
region_sales = df.groupby("Region")["TotalSales"].sum()
ax.pie(region_sales.values, labels=region_sales.index, autopct="%1.1f%%",
       colors=["#4c8bf5", "#e07856", "#6fbf73", "#f5c26b", "#a084e8"])
ax.set_title("Sales Distribution by Region")
charts["region"] = fig_to_base64(fig)

# Chart 5: Monthly sales trend
fig, ax = plt.subplots(figsize=(7, 4))
monthly = df.set_index("Date").resample("ME")["TotalSales"].sum()
ax.plot(monthly.index, monthly.values, marker="o", color="#4c8bf5")
ax.set_title("Monthly Sales Trend (2024)")
ax.set_ylabel("Total Sales")
fig.autofmt_xdate()
charts["trend"] = fig_to_base64(fig)

log("\n[CHARTS] Generated 5 visual summaries: missing-values comparison, row count, "
    "sales by category, sales by region, monthly trend.")

# ---------------------------------------------------------------------------
# 8. BUILD HTML REPORT
# ---------------------------------------------------------------------------
def stat_rows(series, label):
    return f"<tr><td>{label}</td><td>{series}</td></tr>"

missing_table_rows = "".join(
    f"<tr><td>{c}</td><td>{missing_before[c]}</td><td>{missing_after.get(c, 0)}</td></tr>"
    for c in missing_before.index
)

log_html = "\n".join(f"<li>{line}</li>" for line in log_lines if line.strip() and not line.startswith("="))

html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Data Cleaning & Reporting Automation</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, Arial, sans-serif; margin: 0; padding: 0; background: #f5f6f8; color: #1d1d1f; }}
  .wrap {{ max-width: 960px; margin: 0 auto; padding: 32px 24px 80px; }}
  h1 {{ font-size: 26px; margin-bottom: 4px; }}
  .subtitle {{ color: #666; margin-top: 0; margin-bottom: 28px; }}
  .card {{ background: #fff; border-radius: 10px; padding: 20px 24px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .stat {{ text-align: center; padding: 16px; }}
  .stat .num {{ font-size: 28px; font-weight: 700; color: #4c8bf5; }}
  .stat .lab {{ color: #666; font-size: 13px; margin-top: 4px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #eee; }}
  th {{ color: #666; font-weight: 600; }}
  img {{ max-width: 100%; border-radius: 6px; }}
  .stat-row {{ display: flex; }}
  h2 {{ font-size: 18px; margin-top: 0; }}
  ul.log {{ font-size: 13px; color: #333; line-height: 1.7; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Data Cleaning & Reporting Automation</h1>
  <p class="subtitle">Generated {datetime.now().strftime('%B %d, %Y at %H:%M')} · Source: raw_sales_data.csv</p>

  <div class="card stat-row">
    <div class="stat" style="flex:1"><div class="num">{n_rows_before}</div><div class="lab">Raw rows</div></div>
    <div class="stat" style="flex:1"><div class="num">{n_rows_after}</div><div class="lab">Cleaned rows</div></div>
    <div class="stat" style="flex:1"><div class="num">{exact_dupes + id_dupes}</div><div class="lab">Duplicates removed</div></div>
    <div class="stat" style="flex:1"><div class="num">{int(missing_before.sum())}</div><div class="lab">Missing values (raw)</div></div>
    <div class="stat" style="flex:1"><div class="num">{int(missing_after.sum())}</div><div class="lab">Missing values (clean)</div></div>
  </div>

  <div class="card">
    <h2>Row Count: Raw vs Cleaned</h2>
    <img src="data:image/png;base64,{charts['rows']}">
  </div>

  <div class="card">
    <h2>Missing Values — Before vs After</h2>
    <table>
      <tr><th>Column</th><th>Missing (raw)</th><th>Missing (cleaned)</th></tr>
      {missing_table_rows}
    </table>
    <br>
    <img src="data:image/png;base64,{charts['missing']}">
  </div>

  <div class="card grid2">
    <div>
      <h2>Sales by Category</h2>
      <img src="data:image/png;base64,{charts['category']}">
    </div>
    <div>
      <h2>Sales by Region</h2>
      <img src="data:image/png;base64,{charts['region']}">
    </div>
  </div>

  <div class="card">
    <h2>Monthly Sales Trend</h2>
    <img src="data:image/png;base64,{charts['trend']}">
  </div>

  <div class="card">
    <h2>Cleaning Steps Log</h2>
    <ul class="log">
      {log_html}
    </ul>
  </div>
</div>
</body>
</html>
"""

with open(REPORT_PATH, "w") as f:
    f.write(html)

log(f"\n[REPORT] HTML report saved to {REPORT_PATH}")
print("\nDONE.")
