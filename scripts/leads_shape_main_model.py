"""Two last checks of the MAIN model (asinh OLS, province x year + forest decile x year FE, controls of 2000 x year).

1. Leads test. In the Berman design, the price index of t+2 predicts today's deforestation as well as the index
   of t (0.98 vs 1.04, notebook 4 section 13): exposed cells were on different paths. The controls and province x
   year fixed effects are meant to fix this, but the test had only been run on the detrended index. Here: the
   main model with ln index of t, t+1 and t+2 (2001-2023, so that t+2 exists), and the same with cell trends.
   If the controls work, the leads should be close to zero.

2. Shape of the price effect. The main model (and DML) assumes deforestation moves linearly with ln(index).
   We remove the fixed effects and controls from both (Frisch-Waugh-Lovell residuals), then:
   - bin scatter: mean residual deforestation in 20 quantile bins of the residual index;
   - quadratic term: residual y on residual index and its square (centred);
   - asymmetry: separate slopes for positive and negative price shocks (rises vs falls).
   SE clustered by 0.5 degree block.

Output: data/processed/results/leads_main_9km.csv, shape_main_9km.csv, shape_bins_9km.csv.
Run from the repository root (about 15 minutes, cell trends included; `shape` as argument skips the leads).
"""
import sys
import time
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import T, YEARS, load, log, panel

warnings.filterwarnings("ignore", category=UserWarning)
RES = "data/processed/results/"
SHAPE_ONLY = len(sys.argv) > 1 and sys.argv[1] == "shape"      # skip the leads (already saved)
CTRL = "i(year, pa2000, ref=2001) + i(year, lcattle, ref=2001) + i(year, avg_suit, ref=2001)"
FE = "cell_id + pt + fy"

c, alpha, prices, Y = load()
d = panel(c, alpha, prices, Y)
n = len(c)
L = d.lnP.to_numpy(np.float64).reshape(n, T)
for k in (1, 2):
    f = np.full_like(L, np.nan)
    f[:, :-k] = L[:, k:]
    d[f"lnP_f{k}"] = f.ravel()


def tidy(fit, model):
    t = fit.tidy().reset_index().rename(columns={"Coefficient": "term"})
    t = t[t.term.str.startswith("lnP")]
    t.insert(0, "model", model)
    t["N"] = fit._N
    return t


# ---------------------------------------------------------------- 1. leads
d23 = d[d.year <= 2023]
rows = []
for model, fml in [] if SHAPE_ONLY else [("Main model, index t only, 2001-2023", f"y ~ lnP + {CTRL} | {FE}"),
                   ("Main model, index t, t+1, t+2, 2001-2023", f"y ~ lnP + lnP_f1 + lnP_f2 + {CTRL} | {FE}"),
                   ("Main model + cell trends, index t, t+1, t+2, 2001-2023",
                    f"y ~ lnP + lnP_f1 + lnP_f2 + {CTRL} | cell_id[t] + pt + fy")]:
    t0 = time.time()
    try:
        fit = pf.feols(fml, d23, vcov={"CRV1": "block"}, lean=True)
    except Exception as e:
        log(f"{model}: FAILED ({type(e).__name__}: {str(e)[:150]})")
        continue
    rows.append(tidy(fit, model))
    log(f"{model}: " + ", ".join(f"{r.term} {r.Estimate:.3f} ({r['Std. Error']:.3f})" for _, r in rows[-1].iterrows())
        + f"  [{time.time() - t0:.0f} s]")
    pd.concat(rows).to_csv(RES + "leads_main_9km.csv", index=False)
del d23

# ---------------------------------------------------------------- 2. shape
t0 = time.time()
# fixef_rm="none": keep singleton cells (residual 0) so that the residuals stay aligned with the panel rows
ry = pf.feols(f"y ~ {CTRL} | {FE}", d, vcov="iid", fixef_rm="none").resid()
rD = pf.feols(f"lnP ~ {CTRL} | {FE}", d, vcov="iid", fixef_rm="none").resid()
assert len(ry) == len(rD) == len(d), "rows dropped by the fixed effects: residuals not aligned"
log(f"residuals [{time.time() - t0:.0f} s]; SD of residual index {rD.std():.4f}")
block = pd.factorize(d.block)[0]


def ols_clustered(yv, X):
    """OLS of yv on the columns of X (no constant: residuals have mean 0), SE clustered by block."""
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ yv
    e = yv - X @ b
    sc = np.column_stack([np.bincount(block, X[:, j] * e) for j in range(X.shape[1])])
    g = block.max() + 1
    V = XtX_inv @ (sc.T @ sc) @ XtX_inv * g / (g - 1)
    return b, np.sqrt(np.diag(V))


sq = rD ** 2 - (rD ** 2).mean()
pos, neg = np.where(rD > 0, rD, 0.0), np.where(rD <= 0, rD, 0.0)
tests = []
for name, X, terms in [("linear", rD[:, None], ["slope"]),
                       ("quadratic", np.c_[rD, sq], ["slope", "square"]),
                       ("asymmetry", np.c_[pos, neg], ["slope, price rises", "slope, price falls"])]:
    b, se = ols_clustered(ry, X)
    for t_, bb, ss in zip(terms, b, se):
        tests.append({"test": name, "term": t_, "estimate": bb, "se": ss, "t": bb / ss})
tests = pd.DataFrame(tests)
print(tests.round(3).to_string())
tests.to_csv(RES + "shape_main_9km.csv", index=False)

q = pd.qcut(rD, 20, labels=False, duplicates="drop")
bins = pd.DataFrame({"bin": q, "x": rD, "y": ry}).groupby("bin").agg(x=("x", "mean"), y=("y", "mean"), n=("y", "size"))
bins["y_se_iid"] = pd.DataFrame({"bin": q, "y": ry}).groupby("bin").y.std() / np.sqrt(bins.n)
bins.to_csv(RES + "shape_bins_9km.csv")
log("done")
