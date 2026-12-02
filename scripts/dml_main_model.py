"""Two requests of the professor (02.12.2026) on the MAIN model (asinh OLS, beta 0.37; PPML 0.37):

1. Standardized effect: the effect of a one standard deviation move of the log price index instead of a 1% move.
   The SD that matters is the one of the variation the model uses, i.e. of ln(index) AFTER the fixed effects and
   controls of the model (Frisch-Waugh-Lovell residual). The raw SD mostly measures permanent differences between
   cells, which the cell fixed effects remove, and would overstate the effect. Both are reported.

2. Double/debiased machine learning (Chernozhukov et al. 2018), partially linear model:
       y = theta * lnP + g(X, year) + fixed effects + e
   The controls (characteristics of 2000 x year) enter the main model linearly, one slope per year. DML lets them
   act through an unknown function g learned by gradient boosted trees, so theta does not depend on that shape.
   Panel version (within-group approach of Clarke and Polselli 2025, Econometrics Journal):
     a. remove the fixed effects from y and lnP (FWL);
     b. predict each with boosted trees from X and the year, out of fold (5 folds of whole 0.5 degree blocks,
        so a cell is never predicted by a model trained on its neighbours);
     c. remove the fixed effects from the predictions too (g is defined up to the fixed effects), take the
        residuals, and regress residual y on residual lnP: theta. SE clustered by 0.5 degree block.
   DML only relaxes the shape of the OBSERVED controls; it does not address unobserved confounders (that is the
   sensitivity analysis, notebook 4 section 16). It also keeps the effect of lnP linear: the shape of the price
   effect is checked separately (bins of the residual index, notebook 4).

   Variants:
     L  check: the main model's own linear controls, refitted out of fold (one regression per year) -> about 0.37
     A  fixed effects of the main model; trees on share protected, ln cattle, average suitability, forest cover
        2000 and the year (flexible version of the main controls)
     B  as A without the forest decile x year fixed effects: forest cover enters only through the trees
     C  as A plus latitude and longitude: the trees can also learn smooth regional trends (more demanding)

Output: data/processed/results/dml_9km.csv and standardized_9km.csv.
Run from the repository root:  python scripts/dml_main_model.py        (all cells, about 45 min, 8 GB)
                               python scripts/dml_main_model.py test   (5% of the cells, nothing saved)
"""
import sys
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from main_model_data import CONTROLS, T, YEARS, demeaner, fe_codes, load, log, partial_out

warnings.filterwarnings("ignore", category=RuntimeWarning)
TEST = len(sys.argv) > 1 and sys.argv[1] == "test"
RES = "data/processed/results/"
K_FOLDS, TRAIN_MAX, SEED = 5, 3_000_000, 0
MAIN_FE = ["cell", "province x year", "forest decile x year"]

c, alpha, prices, Y = load()
if TEST:
    keep = np.random.default_rng(1).random(len(c)) < 0.05
    c, alpha, Y = c[keep].reset_index(drop=True), alpha[keep], Y[keep]
    log(f"TEST: {len(c):,} cells")
n = len(c)
codes, yr = fe_codes(c)
y = Y.ravel()
D = np.log(alpha @ prices.T).ravel()
N = len(y)
Zc = c[CONTROLS].to_numpy(float)
block = pd.factorize(np.repeat(((c.row // 6) * 720 + c.col // 6).to_numpy(), T))[0]


def clustered(rY, rD):
    """theta and its SE clustered by 0.5 degree block (small-sample factor G / (G - 1))."""
    theta = rD @ rY / (rD @ rD)
    s = np.bincount(block, rD * (rY - theta * rD))
    g = block.max() + 1
    return theta, np.sqrt(g / (g - 1) * (s @ s)) / (rD @ rD)


# ---------------------------------------------------------------- 1. standardized effect
rows = []
for step, fe, ctrl in [("1. Cell + country x year FE", ["cell", "country x year"], False),
                       ("4. Province x year FE (with 2 and 3)", MAIN_FE, True)]:
    dm = demeaner(codes, fe)
    if ctrl:
        vd, zv, G, _ = partial_out(dm, Zc, yr, {"D": D})
        rss = vd["D"] @ vd["D"] - zv["D"] @ np.linalg.solve(G, zv["D"])
        sd_fe = vd["D"].std()
    else:
        Dd = dm(D[:, None])[:, 0]
        rss, sd_fe = Dd @ Dd, Dd.std()
    rows.append({"model": step, "sd_raw": D.std(), "sd_after_fe": sd_fe, "sd_after_fe_and_controls": np.sqrt(rss / N)})
    log(f"{step}: SD of ln index raw {D.std():.3f}, after FE {sd_fe:.4f}, after FE and controls {np.sqrt(rss / N):.4f}")
std = pd.DataFrame(rows).set_index("model")
ols = pd.read_csv(RES + "controls_9km.csv").query("check == 'price index'").set_index("model")
ppml = pd.read_csv(RES + "ppml_main_9km.csv").set_index("model")
for col, tab in [("asinh OLS", ols), ("PPML", ppml)]:
    std[f"beta {col}"] = tab.Estimate.reindex(std.index)
    std[f"SE {col}"] = tab["Std. Error"].reindex(std.index)
    std[f"effect of 1 SD, % ({col})"] = 100 * std[f"beta {col}"] * std.sd_after_fe_and_controls
    std[f"effect of 1 raw SD, % ({col}, not used)"] = 100 * std[f"beta {col}"] * std.sd_raw
print(std.round(4).T.to_string())
if not TEST:
    std.to_csv(RES + "standardized_9km.csv")

# ---------------------------------------------------------------- 2. DML
ub = np.unique(block)
fold_of_block = np.random.default_rng(SEED).permutation(len(ub)) % K_FOLDS
fold = fold_of_block[block]
year = np.tile(np.array(YEARS, dtype=np.float32), n)
rep = lambda v: np.repeat(np.asarray(v, dtype=np.float32), T)
F_base = np.column_stack([rep(c.pa2000), rep(c.lcattle), rep(c.avg_suit), rep(np.log1p(c.forest25_px)), year])
F_loc = np.column_stack([F_base, rep(c.lat), rep(c.lon)])


def oof_trees(target, F):
    """Out-of-fold predictions of `target` from features F (boosted trees), and the out-of-fold R2."""
    pred = np.empty(N)
    rng = np.random.default_rng(SEED)
    for k in range(K_FOLDS):
        tr, te = np.flatnonzero(fold != k), np.flatnonzero(fold == k)
        if len(tr) > TRAIN_MAX:
            tr = rng.choice(tr, TRAIN_MAX, replace=False)
        m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.1, max_leaf_nodes=63, min_samples_leaf=200,
                                          early_stopping=True, validation_fraction=0.1, random_state=SEED)
        m.fit(F[tr], target[tr])
        pred[te] = m.predict(F[te])
    return pred, 1 - ((target - pred) ** 2).sum() / ((target - target.mean()) ** 2).sum()


def oof_linear(target):
    """Check: out-of-fold version of the main model's controls (one linear regression on X per year)."""
    pred = np.empty(N)
    X1 = np.c_[np.ones(n), Zc]
    for t in range(T):
        rows_t = np.arange(t, N, T)
        for k in range(K_FOLDS):
            tr, te = rows_t[fold[rows_t] != k], rows_t[fold[rows_t] == k]
            b = np.linalg.lstsq(X1[tr // T], target[tr], rcond=None)[0]
            pred[te] = X1[te // T] @ b
    return pred, 1 - ((target - pred) ** 2).sum() / ((target - target.mean()) ** 2).sum()


VARIANTS = [("L. Check: main model's linear controls, out of fold", MAIN_FE, None),
            ("A. Trees on the controls of 2000 and year", MAIN_FE, F_base),
            ("B. As A, forest cover only through the trees", ["cell", "province x year"], F_base),
            ("C. As A, plus latitude and longitude", MAIN_FE, F_loc)]
out, cache = [], {}
for name, fe, F in VARIANTS:
    t0 = time.time()
    key = tuple(fe)
    if key not in cache:
        dm = demeaner(codes, fe)
        cache[key] = (dm, *dm(np.c_[y, D]).T)
    dm, yd, Dd = cache[key]
    (py, r2y), (pD, r2D) = (oof_linear(yd), oof_linear(Dd)) if F is None else (oof_trees(yd, F), oof_trees(Dd, F))
    P = dm(np.c_[py, pD])                       # g is defined up to the fixed effects
    rY, rD = yd - P[:, 0], Dd - P[:, 1]
    theta, se = clustered(rY, rD)
    b0, se0 = clustered(yd, Dd)                 # same fixed effects, no controls
    out.append({"variant": name, "theta": theta, "se": se, "ci_low": theta - 1.96 * se, "ci_high": theta + 1.96 * se,
                "oof_r2_y": r2y, "oof_r2_lnP": r2D, "beta_same_fe_no_controls": b0, "N": N, "folds": K_FOLDS})
    log(f"{name}: theta {theta:.3f} ({se:.3f}); out-of-fold R2 y {r2y:.3f}, lnP {r2D:.3f}; "
        f"no controls {b0:.3f}; {time.time() - t0:.0f} s")
    if not TEST:
        pd.DataFrame(out).to_csv(RES + "dml_9km.csv", index=False)
log("done")
