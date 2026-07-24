"""
Generates a realistic MESSY sales dataset to simulate real-world data
quality issues: missing values, duplicates, inconsistent formatting.
"""
import numpy as np
import pandas as pd
import random

np.random.seed(42)
random.seed(42)

N = 600

customers = ["Aarav Shah", "Priya Nair", "John Mathew", "Fatima Khan", "Rohit Verma",
             "Sara D'Souza", "Vikram Rao", "Emily Chen", "Arjun Kumar", "Laila Ahmed"]

categories_clean = ["Electronics", "Groceries", "Clothing", "Furniture", "Stationery"]
# messy variants that should all map back to the clean categories above
category_variants = {
    "Electronics": ["electronics", "ELECTRONICS", " Electronics", "Electronic"],
    "Groceries": ["groceries", "Grocery", "GROCERIES ", "groceries "],
    "Clothing": ["clothing", "Cloths", "CLOTHING", " Clothing"],
    "Furniture": ["furniture", "FURNITURE", "Furnitures", " furniture"],
    "Stationery": ["stationery", "Stationary", "STATIONERY", " stationery"],
}

regions = ["North", "South", "East", "West"]

date_formats = ["%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y", "%d-%b-%Y"]

rows = []
for i in range(1, N + 1):
    cat_clean = random.choice(categories_clean)
    cat_messy = random.choice(category_variants[cat_clean] + [cat_clean])

    qty = np.random.randint(1, 20)
    price = round(np.random.uniform(50, 5000), 2)

    # introduce missing values (~8% quantity, ~6% price, ~10% region)
    if random.random() < 0.08:
        qty = np.nan
    if random.random() < 0.06:
        price = np.nan
    region = random.choice(regions)
    if random.random() < 0.10:
        region = np.nan

    # random date with inconsistent formatting
    day = np.random.randint(1, 28)
    month = np.random.randint(1, 13)
    year = 2024
    fmt = random.choice(date_formats)
    date_str = pd.Timestamp(year=year, month=month, day=day).strftime(fmt)

    total = round(qty * price, 2) if not (pd.isna(qty) or pd.isna(price)) else np.nan

    rows.append({
        "OrderID": f"ORD{1000+i}",
        "Date": date_str,
        "Customer": random.choice(customers),
        "Category": cat_messy,
        "Region": region,
        "Quantity": qty,
        "Price": price,
        "TotalSales": total,
    })

df = pd.DataFrame(rows)

# inject exact duplicate rows (~4%)
dupes = df.sample(frac=0.04, random_state=1)
df = pd.concat([df, dupes], ignore_index=True)

# inject a few duplicate OrderIDs with different data (data entry errors)
for idx in df.sample(5, random_state=2).index:
    df.loc[idx, "OrderID"] = df.loc[df.index[0], "OrderID"]

df = df.sample(frac=1, random_state=3).reset_index(drop=True)  # shuffle
df.to_csv("/home/claude/raw_sales_data.csv", index=False)
print(f"Generated {len(df)} rows -> raw_sales_data.csv")
print(df.head(8).to_string())
