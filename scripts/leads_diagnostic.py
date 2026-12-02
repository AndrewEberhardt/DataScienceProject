"""Diagnostic of the leads test of the main model (scripts/leads_shape_main_model.py): the index of t+2 predicts
today's deforestation as much as the index of t (0.43 vs 0.44), while the index of t+1 does not (0.01).

1. How are the residual indices of t-2 ... t+2 related, after the fixed effects and controls of the main model?
   If they are strongly correlated, the regression cannot separate them and splits the effect arbitrarily.
2. Distributed lags and leads: deforestation on the indices of t-2 ... t+2 together (2003-2023).
3. The world prices themselves: autocorrelation of the yearly changes of each crop price (lags 1 and 2).
   A negative lag-1 and positive lag-2 autocorrelation (price spikes that revert after one year and come back)
   would explain a t+1 near 0 and a t+2 that mimics t.

Output: data/processed/results/leads_diagnostic_9km.csv (+ printed tables). Run from the repository root (~10 min).
"""
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import CROPS_13, T, YEARS, load, log, panel

warnings.filterwarnings("ignore", category=UserWarning)
RES = "data/processed/results/"
CTRL = "i(year, pa2000, ref=2003) + i(year, lcattle, ref=2003) + i(year, avg_suit, ref=2003)"   # 2003 = first year here
FE = "cell_id + pt + fy"

c, alpha, prices, Y = load()
d = panel(c, alpha, prices, Y)
n = len(c)
L = d.lnP.to_numpy(np.float64).reshape(n, T)
names = {-2: "lnP_m2", -1: "lnP_m1", 0: "lnP", 1: "lnP_f1", 2: "lnP_f2"}
for k, nm in names.items():
    if k == 0:
        continue
    f = np.full_like(L, np.nan)
    if k > 0:
        f[:, :-k] = L[:, k:]
    else:
        f[:, -k:] = L[:, :k]
    d[nm] = f.ravel()
d = d[(d.year >= 2003) & (d.year <= 2023)].reset_index(drop=True)
log(f"panel 2003-2023: {len(d):,} rows")

out = []
# 1. correlations of the residual indices
res = {}
for k, nm in names.items():
    res[k] = pf.feols(f"{nm} ~ {CTRL} | {FE}", d, vcov="iid", fixef_rm="none").resid()
R = pd.DataFrame(res)
corr = R.corr()
corr.index = corr.columns = [f"t{k:+d}" if k else "t" for k in names]
print("\nCorrelation of the residual log index (after FE and controls), 2003-2023:")
print(corr.round(2).to_string())
for a in corr.index:
    for b in corr.columns:
        out.append({"part": "residual index correlation", "a": a, "b": b, "value": corr.loc[a, b]})

# 2. distributed lags and leads
fit = pf.feols(f"y ~ lnP_m2 + lnP_m1 + lnP + lnP_f1 + lnP_f2 + {CTRL} | {FE}", d, vcov={"CRV1": "block"}, lean=True)
t = fit.tidy().loc[list(names.values())]
print("\nDeforestation on the index of t-2 ... t+2 together (main model, 2003-2023):")
print(t[["Estimate", "Std. Error"]].round(3).to_string())
for term, r in t.iterrows():
    out.append({"part": "distributed lags and leads", "a": term, "b": "estimate", "value": r.Estimate})
    out.append({"part": "distributed lags and leads", "a": term, "b": "se", "value": r["Std. Error"]})

# 3. world prices: autocorrelation of yearly changes
lp = pd.DataFrame(np.log(prices), index=YEARS, columns=CROPS_13)
dp = lp.diff().dropna()
ac = pd.DataFrame({"lag 1": dp.apply(lambda s: s.autocorr(1)), "lag 2": dp.apply(lambda s: s.autocorr(2))})
ac.loc["mean of the 13 crops"] = ac.mean()
print("\nAutocorrelation of yearly changes of ln real price, 2001-2025:")
print(ac.round(2).to_string())
for crop, r in ac.iterrows():
    out.append({"part": "price change autocorrelation", "a": crop, "b": "lag 1", "value": r["lag 1"]})
    out.append({"part": "price change autocorrelation", "a": crop, "b": "lag 2", "value": r["lag 2"]})

pd.DataFrame(out).to_csv(RES + "leads_diagnostic_9km.csv", index=False)
log("done")
