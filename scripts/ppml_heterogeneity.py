"""PPML check of the clearest heterogeneity of the main model: the effect by forest cover in 2000 (asinh OLS: low
deciles 1-3 0.21, middle 4-7 0.41, high 8-10 0.53; scripts/heterogeneity_main_model.py).

Same PPML main model as scripts/ppml_main_model.py (pixel counts; cell + province x year + forest decile x year
FE; controls of 2000 x year; SE clustered by 0.5 degree block), with one slope of ln(index) per forest group. As
for the main model, all cells do not fit in memory: same 5 disjoint random groups of 20% of the cells (seeds
100-104), estimates averaged, SE of the mean scaled by the ratio found for the Berman design
(results/ppml_main_9km.csv, column scale).

Output: data/processed/results/ppml_heterogeneity_9km.csv (per group of cells and mean). About 25 minutes.
"""
import time
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import T, load, log, panel

warnings.filterwarnings("ignore", category=UserWarning)
OUT = "data/processed/results/ppml_heterogeneity_9km.csv"
CTRL = " + i(year, pa2000, ref=2001) + i(year, lcattle, ref=2001) + i(year, avg_suit, ref=2001)"
SCALE = pd.read_csv("data/processed/results/ppml_main_9km.csv").scale.iloc[0]

c_all, alpha_all, prices, Y_all = load()
c_all["forest"] = np.select([c_all.fdec <= 3, c_all.fdec <= 7], ["low (deciles 1-3)", "middle (4-7)"], "high (8-10)")
group = np.random.default_rng(100).integers(0, 5, len(c_all))       # same groups as ppml_main_model.py folds

rows = []
for g in range(5):
    t0 = time.time()
    keep = group == g
    c, alpha, Y = c_all[keep].reset_index(drop=True), alpha_all[keep], Y_all[keep]
    d = panel(c, alpha, prices, Y)
    d["forest"] = np.repeat(c.forest.to_numpy(), T)
    fit = pf.fepois(f"loss ~ i(forest, lnP){CTRL} | cell_id + pt + fy", d, vcov={"CRV1": "block"}, lean=True,
                    demeaner=pf.LsmrDemeaner(fixef_maxiter=1000))
    t = fit.tidy().reset_index().rename(columns={"Coefficient": "term"})
    t = t[t.term.str.contains("lnP")]
    for _, r in t.iterrows():
        rows.append({"cells": f"group {g + 1}", "forest": r.term.split("::")[1].rsplit(":", 1)[0],
                     "estimate": r.Estimate, "se": r["Std. Error"]})
    log(f"group {g + 1}: " + ", ".join(f"{x['forest']} {x['estimate']:.3f}" for x in rows[-len(t):])
        + f" [{time.time() - t0:.0f} s]")
    del d, fit
    pd.DataFrame(rows).to_csv(OUT, index=False)

out = pd.DataFrame(rows)
mean = out.groupby("forest").agg(estimate=("estimate", "mean"),
                                 se=("se", lambda s: np.sqrt((s ** 2).sum()) / len(s) * SCALE)).reset_index()
mean["cells"] = "mean of the 5 groups (all cells)"
out = pd.concat([out, mean], ignore_index=True)
out.to_csv(OUT, index=False)
print(mean.round(3).to_string())
log("done")
