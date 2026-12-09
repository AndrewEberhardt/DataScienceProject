"""Heterogeneity of the MAIN model by available agricultural land (professor's request, 09.12.2026).

Provinces are split at the median (over the 1,275 provinces of the sample) of their cropland share
(data/processed/province_cropland.csv, built by scripts/build_cropland.py from GAEZ v4 / GLC-SHARE):
  LA1  provinces with much agricultural land already (cropland share above the median, 18.6%)
  LA0  provinces with little agricultural land (at or below the median)
Hypothesis: where farmland already exists, higher crop prices can be met on it, so the price effect on
deforestation should be weaker in LA1 than in LA0.

Regressions (main model: cell + province x year + forest decile x year FE, controls of 2000 x year, SE by 0.5 degree
block). LA is a province characteristic, so province x year FE are nested within each group.
  separate   the main model estimated on LA0 cells and on LA1 cells (two regressions, the figure)
  pooled     one regression with lnP + lnP x LA1 (same controls and FE as the main model): the coefficient of
             lnP x LA1 is the difference LA1 - LA0, with its SE (the formal test)
  leads      (asinh only, 2001-2023) lnP, lnP(t+1), lnP(t+2), each x LA, to see in which group the lead problem is
Estimators: asinh OLS on all cells (also with SE by country for the pooled test), and PPML on pixel counts as in
scripts/ppml_main_model.py: 5 disjoint random groups of 20% of the cells (seeds 100-104), estimates averaged, SE of
the mean scaled by the ratio found for the Berman design (results/ppml_main_9km.csv, column scale).

Output: data/processed/results/heterogeneity_land_9km.csv. Run from the repository root (about 60 minutes, 12 GB).
`python scripts/heterogeneity_land.py asinh` or `ppml` runs only one estimator (rows of the other are kept).
"""
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import T, load, log, panel

warnings.filterwarnings("ignore", category=UserWarning)
OUT = "data/processed/results/heterogeneity_land_9km.csv"
CTRL = "i(year, pa2000, ref=2001) + i(year, lcattle, ref=2001) + i(year, avg_suit, ref=2001)"
FE = "cell_id + pt + fy"
SCALE = pd.read_csv("data/processed/results/ppml_main_9km.csv").scale.iloc[0]
RUN = sys.argv[1:] or ["asinh", "ppml"]

c_all, alpha_all, prices, Y_all = load()
crop = pd.read_csv("data/processed/province_cropland.csv").set_index("gid_1").cropland_share
c_all["cropland"] = c_all.gid_1.map(crop)
assert c_all.cropland.notna().all(), "cells without a cropland share"
MEDIAN = crop[crop.index.isin(c_all.gid_1)].median()
c_all["LA1"] = (c_all.cropland > MEDIAN).astype(np.float32)
log(f"median cropland share {MEDIAN:.2f}%: LA1 {int(c_all.LA1.sum()):,} cells, LA0 {int((1 - c_all.LA1).sum()):,}")

rows = [] if not os.path.exists(OUT) else [r for r in pd.read_csv(OUT).to_dict("records") if r["estimator"] not in RUN]


def add(estimator, regression, term, fit, cells, extra=None):
    t = fit.tidy()
    r = t.loc[term]
    rows.append({"estimator": estimator, "regression": regression, "term": term, "estimate": r.Estimate,
                 "se": r["Std. Error"], "p": r["Pr(>|t|)"], "cells": cells, "median_cropland": MEDIAN,
                 **(extra or {})})
    pd.DataFrame(rows).to_csv(OUT, index=False)


def loss_share(c):
    ha = c[[f"loss25_{y}" for y in range(2001, 2026)]].to_numpy().sum(1) * c.pixel_area_ha.to_numpy()
    return {"LA0": ha[c.LA1.to_numpy() == 0].sum() / ha.sum(), "LA1": ha[c.LA1.to_numpy() == 1].sum() / ha.sum()}


if "asinh" in RUN:
    share = loss_share(c_all)
    d = panel(c_all, alpha_all, prices, Y_all, extra=("LA1",))
    d["lnP_LA1"] = d.lnP * d.LA1
    d["country"] = np.repeat(pd.factorize(c_all.iso3)[0], T)
    for g in (0, 1):
        t0 = time.time()
        fit = pf.feols(f"y ~ lnP + {CTRL} | {FE}", d[d.LA1 == g], vcov={"CRV1": "block"}, lean=True)
        add("asinh", "separate", "lnP", fit, "all", {"group": f"LA{g}", "share_of_loss": share[f"LA{g}"]})
        log(f"asinh LA{g}: {rows[-1]['estimate']:.3f} ({rows[-1]['se']:.3f}) [{time.time() - t0:.0f} s]")
    for vc in ("block", "country"):
        t0 = time.time()
        fit = pf.feols(f"y ~ lnP + lnP_LA1 + {CTRL} | {FE}", d, vcov={"CRV1": vc}, lean=True)
        for term in ("lnP", "lnP_LA1"):
            add("asinh", "pooled", term, fit, "all", {"cluster": vc})
        log(f"asinh pooled ({vc}): LA0 {rows[-2]['estimate']:.3f}, LA1 - LA0 {rows[-1]['estimate']:.3f} "
            f"({rows[-1]['se']:.3f}, p {rows[-1]['p']:.3f}) [{time.time() - t0:.0f} s]")
    # leads by group (2001-2023 so that t+2 exists)
    L = d.lnP.to_numpy(np.float64).reshape(len(c_all), T)
    for k in (1, 2):
        f = np.full_like(L, np.nan)
        f[:, :-k] = L[:, k:]
        d[f"lnP_f{k}"] = f.ravel()
    d["la"] = np.where(d.LA1 == 1, "LA1", "LA0")
    t0 = time.time()
    fit = pf.feols(f"y ~ i(la, lnP) + i(la, lnP_f1) + i(la, lnP_f2) + {CTRL} | {FE}", d[d.year <= 2023],
                   vcov={"CRV1": "block"}, lean=True)
    for term in fit.tidy().index:
        if "lnP" in term:
            add("asinh", "leads", term, fit, "all")
    log(f"asinh leads [{time.time() - t0:.0f} s]")
    del d, fit

if "ppml" in RUN:
    group = np.random.default_rng(100).integers(0, 5, len(c_all))       # same groups as ppml_main_model.py folds
    for g in range(5):
        keep = group == g
        c, alpha, Y = c_all[keep].reset_index(drop=True), alpha_all[keep], Y_all[keep]
        d = panel(c, alpha, prices, Y, extra=("LA1",))
        d["lnP_LA1"] = d.lnP * d.LA1
        for la in (0, 1):
            t0 = time.time()
            fit = pf.fepois(f"loss ~ lnP + {CTRL} | {FE}", d[d.LA1 == la], vcov={"CRV1": "block"}, lean=True,
                            demeaner=pf.LsmrDemeaner(fixef_maxiter=1000))
            add("ppml", "separate", "lnP", fit, f"group {g + 1}", {"group": f"LA{la}"})
            log(f"ppml group {g + 1} LA{la}: {rows[-1]['estimate']:.3f} [{time.time() - t0:.0f} s]")
        t0 = time.time()
        fit = pf.fepois(f"loss ~ lnP + lnP_LA1 + {CTRL} | {FE}", d, vcov={"CRV1": "block"}, lean=True,
                        demeaner=pf.LsmrDemeaner(fixef_maxiter=1000))
        for term in ("lnP", "lnP_LA1"):
            add("ppml", "pooled", term, fit, f"group {g + 1}", {"cluster": "block"})
        log(f"ppml group {g + 1} pooled: diff {rows[-1]['estimate']:.3f} [{time.time() - t0:.0f} s]")
        del d, fit
    out = pd.DataFrame(rows)
    p = out[(out.estimator == "ppml") & out.cells.str.startswith("group")].fillna({"group": "", "cluster": ""})
    mean = p.groupby(["regression", "term", "group", "cluster"]).agg(
        estimate=("estimate", "mean"), se=("se", lambda s: np.sqrt((s ** 2).sum()) / len(s) * SCALE)).reset_index()
    from scipy.stats import norm
    mean["p"] = 2 * norm.sf(np.abs(mean.estimate / mean.se))
    mean["cells"], mean["estimator"], mean["median_cropland"] = "mean of the 5 groups (all cells)", "ppml", MEDIAN
    share = loss_share(c_all)
    mean["share_of_loss"] = mean.group.map(share)
    rows += mean.replace({"group": {"": np.nan}, "cluster": {"": np.nan}}).to_dict("records")
    pd.DataFrame(rows).to_csv(OUT, index=False)

out = pd.DataFrame(rows)
print(out[~out.cells.astype(str).str.startswith("group")].round(4).to_string())
log("done")
