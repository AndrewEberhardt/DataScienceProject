"""World commodity prices from the World Bank Pink Sheet (annual, 1960-2025).

Input: data/raw/crops/CMO-Historical-Data-Annual.xlsx (World Bank, Commodity Markets, "Annual prices",
updated on September 02, 2026), sheets "Annual Prices (Real)" (real 2010 US dollars, deflated by the World
Bank with the MUV index) and "Annual Prices (Nominal)".
Output: data/processed/commodity_prices_annual.csv, one row per year and commodity:
year, commodity, price_real, price_nominal, unit, log_price_real.
The 13 crops of the price index use `price_real` (see CROPS in scripts/main_model_data.py).
Run from the repository root (a few seconds):  python scripts/build_prices.py [output path]
"""
import sys

import numpy as np
import pandas as pd

RAW = "data/raw/crops/CMO-Historical-Data-Annual.xlsx"
OUT = sys.argv[1] if len(sys.argv) > 1 else "data/processed/commodity_prices_annual.csv"


def read_sheet(sheet, value):
    """Long table (year, commodity, unit, value) from one Pink Sheet sheet: names in row 7, units in row 8."""
    d = pd.read_excel(RAW, sheet, header=None)
    names, units = d.iloc[6, 1:], d.iloc[7, 1:]
    body = d.iloc[8:]
    body = body[pd.to_numeric(body[0], errors="coerce").notna()]      # keep the year rows only
    out = []
    for j in names.index:
        if pd.isna(names[j]):
            continue
        out.append(pd.DataFrame({"year": body[0].astype(int).values, "commodity": str(names[j]).strip(),
                                 "unit": units[j], value: pd.to_numeric(body[j], errors="coerce").values}))
    return pd.concat(out, ignore_index=True)


real = read_sheet("Annual Prices (Real)", "price_real")
nominal = read_sheet("Annual Prices (Nominal)", "price_nominal")
prices = real.merge(nominal[["year", "commodity", "price_nominal"]], on=["year", "commodity"], how="outer")
prices = prices.dropna(subset=["price_real", "price_nominal"], how="all")   # years before a series starts
prices["log_price_real"] = np.log(prices.price_real)
prices = prices[["year", "commodity", "price_real", "price_nominal", "unit", "log_price_real"]]
prices.sort_values(["year", "commodity"]).to_csv(OUT, index=False)
print(f"{len(prices)} rows, {prices.commodity.nunique()} commodities, {prices.year.min()}-{prices.year.max()} -> {OUT}")
