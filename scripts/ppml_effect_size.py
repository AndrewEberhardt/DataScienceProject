"""Size of the effect with the PPML elasticities (same formulas as notebook 4, section 15).

For each specification: typical price shock (SD of the log index after the fixed effects), extra loss per year if
all prices rise by 10%, share of 2001-2025 tree cover loss due to price changes (observed loss vs loss with prices
fixed at 2001: L x exp(-beta (lnP - lnP_2001)), the exact counterfactual of a Poisson model), and the 2024 cocoa
spike. Same cells as section 15 (all cells with a price index), 95% CI from the PPML standard errors.

PPML on all cells: the main model does not fit in memory on all cells, so it is estimated on 5 disjoint random
groups of 20% of the cells (scripts/ppml_main_model.py folds) and the 5 estimates are averaged. Standard error of
the mean: sqrt(sum SE_g^2) / 5 assumes independent groups, but the groups share the same 0.5 degree blocks (and
price shocks), so it is too small; it is scaled by the ratio found for the Berman design, the one model also
estimated on all cells at once (SE all cells / SE of the 5-group mean). Saved in results/ppml_main_9km.csv.
The asinh rows are recomputed from controls_9km.csv as a check: they must match effect_size_9km.csv.

Input: results/ppml_ladder_9km.csv (scripts/ppml_main_model.py: all cells for step 1, groups 100-104 for the
5-group mean), results/controls_9km.csv.
Output: data/processed/results/effect_size_ppml_9km.csv. Run from the repository root (about 2 min).
"""
import os

import numpy as np
import pandas as pd
from pyfixest.estimation import demean as fe_demean

from main_model_data import CROPS_15, CROPS_13, DATA, PROV_CACHE, YEARS, log

RES = DATA + "results/"
OUT = RES + "effect_size_ppml_9km.csv"
T = len(YEARS)

# All cells with a price index, as notebook 4 section 15
cells = pd.read_csv(DATA + "grid_cells.csv.gz")
suit = pd.read_csv(DATA + "grid_suitability.csv.gz")
suit.columns = ["cell_id"] + CROPS_15
cells = cells.merge(suit, on="cell_id", how="left")
assert os.path.exists(PROV_CACHE), "run scripts/permutation_main_model.py first (it caches the provinces)"
cells = cells.merge(pd.read_csv(PROV_CACHE), on="cell_id", how="left")
prices = pd.read_csv(DATA + "commodity_prices_annual.csv")
from main_model_data import CROPS
P = pd.DataFrame({k: prices[prices.commodity.isin(s)].groupby("year").price_real.mean() for k, s in CROPS.items()})
P = 100 * P / P.loc[2000]


def log_index(c, Pt):
    S = c[CROPS_13].to_numpy(float)
    tot = S.sum(axis=1, keepdims=True)
    a = np.divide(S, tot, out=np.full_like(S, np.nan), where=tot > 0)
    return np.log(a @ Pt[CROPS_13].to_numpy().T)


lnP = log_index(cells, P.loc[YEARS])
keep = ~np.isnan(lnP[:, 0])
c, lnP = cells[keep].reset_index(drop=True), lnP[keep]
L = c[[f"loss25_{y}" for y in YEARS]].to_numpy(float)
ha = c.pixel_area_ha.to_numpy()[:, None]
n = len(c)
log(f"{n:,} cells")

yr = np.tile(np.arange(T), n)
cell = np.repeat(np.arange(n), T)
sd = {}
for level, col in [("country", "iso3"), ("province", "gid_1")]:
    gy = pd.factorize(pd.Series(np.repeat(c[col].to_numpy(), T)).astype(str) + "_" + yr.astype(str))[0]
    r, _ = fe_demean(lnP.reshape(-1, 1).astype(float), np.c_[cell, gy].astype(np.uint64), np.ones(n * T),
                     tol=1e-8, maxiter=10000)
    sd[level] = r.std()

P_cf = P.loc[YEARS].copy()
P_cf.loc[2024, "cocoa"] = P_cf.loc[2023, "cocoa"]
d_cocoa = lnP[:, YEARS.index(2024)] - log_index(c, P_cf)[:, YEARS.index(2024)]
L24, ha24 = L[:, YEARS.index(2024)], ha[:, 0]
total_ha = (L * ha).sum()

M1, M4 = "1. Cell + country x year FE", "4. Province x year FE (with 2 and 3)"
lad = pd.read_csv(RES + "ppml_ladder_9km.csv")
folds = lad[lad.seed >= 100]
full1 = lad[(lad["sample"] == 1.0) & (lad.model == M1)].iloc[0]


def fold_mean(m):
    g = folds[folds.model == m]
    return g.Estimate.mean(), np.sqrt((g["Std. Error"] ** 2).sum()) / len(g), g


b1, se1, _ = fold_mean(M1)
scale = full1["Std. Error"] / se1                                     # groups share blocks: SE too small
rows = []
for m in [M1, M4]:
    b, se, g = fold_mean(m)
    rows.append({"model": m, "Estimate": b, "Std. Error": se * scale, "se_independent": se, "scale": scale,
                 "sd_across_groups": g.Estimate.std(), "min": g.Estimate.min(), "max": g.Estimate.max(),
                 "n_groups": len(g), "all_cells_direct": full1.Estimate if m == M1 else np.nan})
ppml = pd.DataFrame(rows).set_index("model")
ppml.to_csv(RES + "ppml_main_9km.csv")
log(f"5-group means: step 1 {ppml.loc[M1, 'Estimate']:.3f} (all cells at once {full1.Estimate:.3f}), "
    f"main {ppml.loc[M4, 'Estimate']:.3f} (SE {ppml.loc[M4, 'Std. Error']:.3f}, scale {scale:.2f})")
ppml.loc[M1, ["Estimate", "Std. Error"]] = full1.Estimate, full1["Std. Error"]   # step 1: all cells at once
ols = pd.read_csv(RES + "controls_9km.csv").query("check == 'price index'").set_index("model")
SPECS = [("PPML", "Berman design (step 1)", ppml, "1. Cell + country x year FE", "country"),
         ("PPML", "Main: province x year + controls (step 4)", ppml, "4. Province x year FE (with 2 and 3)", "province"),
         ("asinh (check)", "Berman design (step 1)", ols, "1. Cell + country x year FE", "country"),
         ("asinh (check)", "Main: province x year + controls (step 4)", ols, "4. Province x year FE (with 2 and 3)", "province"),
         ("asinh (check)", "Lower bound: + cell trends (step 5)", ols, "5. + cell trends", "province")]
out_rows = []
for method, spec, tab, model, level in SPECS:
    if model not in tab.index:
        log(f"{method} {spec}: not estimated yet, skipped")
        continue
    e = tab.loc[model]
    for bound, b in [("estimate", e.Estimate), ("low", e.Estimate - 1.96 * e["Std. Error"]),
                     ("high", e.Estimate + 1.96 * e["Std. Error"])]:
        cf = L * np.exp(-b * (lnP - lnP[:, [0]]))                      # prices fixed at 2001
        out_rows.append({"method": method, "spec": spec, "bound": bound, "beta": b, "sd_log_index": sd[level],
                     "typical_shock_pct": 100 * b * sd[level],
                     "ha_per_year_10pct": b * np.log(1.1) * total_ha / T,
                     "share_due_to_prices": ((L - cf) * ha).sum() / total_ha,
                     "mha_due_to_prices": ((L - cf) * ha).sum() / 1e6,
                     "cocoa_2024_pct": 100 * b * d_cocoa.mean(),
                     "cocoa_2024_extra_ha": (L24 * (1 - np.exp(-b * d_cocoa)) * ha24).sum()})
out = pd.DataFrame(out_rows)
out.to_csv(OUT, index=False)
log(f"saved {OUT}")
print(out[out.bound == "estimate"].drop(columns="bound").round(3).to_string())
