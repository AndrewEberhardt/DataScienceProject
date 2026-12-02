"""Sensitivity of the MAIN model (beta 0.37) to unobserved confounders.

1. Cinelli and Hazlett (2020), "Making sense of sensitivity", JRSS-B: robustness values, and bounds on beta for
   a confounder k times as strong as an observed group of controls (formulas of the sensemakr package,
   ovb_partial_r2_bound and adjusted estimate). Benchmarks: province x year (beyond country x year), forest
   deciles x year, and each characteristic of 2000 x year.
2. Oster (2019), "Unobservable selection and coefficient stability", JBES: short regression = Berman design
   (cell + country x year), long regression = main model. delta for beta = 0, and bias-adjusted beta for
   delta = 1 (approximation of Oster's Proposition 2 / psacalc "beta*" formula).

Everything is computed from residual sums of squares after partialling out the fixed effects (Frisch-Waugh-
Lovell), so no regression is rerun with pyfixest. The point estimates match notebook 4 (controls_9km.csv).
Output: data/processed/results/sensitivity_9km.csv. Run from the repository root (about 10 minutes, 10 GB).
"""
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

from main_model_data import CONTROLS, T, demeaner, fe_codes, load, log, partial_out

OUT = "data/processed/results/sensitivity_9km.csv"
warnings.filterwarnings("ignore", category=RuntimeWarning)     # bounds of extreme k (r2 -> 1) give inf / nan
LADDER = pd.read_csv("data/processed/results/controls_9km.csv")
SE_MAIN = LADDER.query("check == 'price index' and model.str.startswith('4.')")["Std. Error"].iloc[0]   # block clusters

c, alpha, prices, Y = load()
codes, yr = fe_codes(c)
Zc = c[CONTROLS].to_numpy(float)
y = Y.ravel()
D = np.log(alpha @ prices.T).ravel()
N = len(y)
K = len(CONTROLS) * (T - 1)                     # 72 controls
groups = {k: list(range(i * (T - 1), (i + 1) * (T - 1))) for i, k in enumerate(CONTROLS)}

FE_SETS = {
    "main": ["cell", "province x year", "forest decile x year"],
    "no forest deciles": ["cell", "province x year"],
    "country instead of province": ["cell", "country x year", "forest decile x year"],
    "Berman design": ["cell", "country x year"],
}


class Fit:
    """Residual sums of squares for one set of fixed effects, with any subset of the 72 controls."""

    def __init__(self, fe, with_controls=True):
        dm = demeaner(codes, fe)
        if with_controls:
            vd, zv, self.G, _ = partial_out(dm, Zc, yr, {"y": y, "D": D})
        else:
            Xd = dm(np.c_[y, D])
            vd, zv, self.G = {"y": Xd[:, 0], "D": Xd[:, 1]}, {"y": np.zeros(0), "D": np.zeros(0)}, np.zeros((0, 0))
        self.yy, self.DD, self.yD = vd["y"] @ vd["y"], vd["D"] @ vd["D"], vd["y"] @ vd["D"]
        self.zy, self.zD = zv["y"], zv["D"]

    def rss(self, drop=()):
        """RSS of y on X, of D on X, of y on (D, X), and beta; X = fixed effects + controls not in `drop`."""
        keep = [j for j in range(len(self.zy)) if j not in set(drop)]
        G, a, b = self.G[np.ix_(keep, keep)], self.zy[keep], self.zD[keep]
        Ga, Gb = (np.linalg.solve(G, a), np.linalg.solve(G, b)) if keep else (a, b)
        ryy, rDD, ryD = self.yy - a @ Ga, self.DD - b @ Gb, self.yD - a @ Gb
        return {"rss_y": ryy, "rss_D": rDD, "rss_y_DX": ryy - ryD ** 2 / rDD, "beta": ryD / rDD}


fits = {}
for name, fe in FE_SETS.items():
    fits[name] = Fit(fe, with_controls=(name != "Berman design"))
    log(f"partialled out: {name}")

main = fits["main"].rss()
beta, se = main["beta"], SE_MAIN
log(f"main beta {beta:.4f} (controls_9km.csv: 0.3693), SE (0.5 degree blocks) {se:.4f}")

# Degrees of freedom of the main model: rows - fixed effects - controls - treatment (approximate: one
# redundant level per extra fixed effect, singletons not removed)
n_fe = sum(len(np.unique(codes[k])) for k in FE_SETS["main"]) - 2
dof = N - n_fe - K - 1
rows = []

# --- 1. Cinelli and Hazlett ---------------------------------------------------------------------------------
r2yd_x = 1 - main["rss_y_DX"] / main["rss_y"]        # partial R2 of the outcome with the price index
t_cl = beta / se                                     # t with clustered SE (conservative)
f_cl = t_cl / np.sqrt(dof)


def rv(f):
    return 0.5 * (np.sqrt(f ** 4 + 4 * f ** 2) - f ** 2) if f > 0 else 0.0


rows += [
    {"block": "Cinelli-Hazlett", "item": "beta", "value": beta},
    {"block": "Cinelli-Hazlett", "item": "SE clustered by 0.5 degree block", "value": se},
    {"block": "Cinelli-Hazlett", "item": "t clustered", "value": t_cl},
    {"block": "Cinelli-Hazlett", "item": "degrees of freedom", "value": dof},
    {"block": "Cinelli-Hazlett", "item": "partial R2 of outcome with price index", "value": r2yd_x},
    # RV for beta = 0 depends only on the point estimate: partial Cohen's f of the index with the outcome.
    # RV for significance uses the clustered t (conservative).
    {"block": "Cinelli-Hazlett", "item": "robustness value RV (beta = 0)", "value": rv(np.sqrt(r2yd_x / (1 - r2yd_x)))},
    {"block": "Cinelli-Hazlett", "item": "robustness value RV (not significant at 5%)",
     "value": rv(f_cl - norm.ppf(0.975) / np.sqrt(dof - 1))},
]

# Benchmarks: partial R2 of each observed group with the index (given the other controls) and with the outcome
# (given the index and the other controls)
sd_ratio = np.sqrt(main["rss_y_DX"] / main["rss_D"])
bench = {}
for k, idx in groups.items():
    r = fits["main"].rss(drop=idx)
    bench[f"{k} x year"] = r
bench["forest deciles x year"] = fits["no forest deciles"].rss()
bench["province x year (beyond country x year)"] = fits["country instead of province"].rss()


def bound(r2dxj, r2yxj, kd, ky):
    """sensemakr::ovb_partial_r2_bound, then the adjusted estimate and t (bias toward zero)."""
    r2dz = kd * r2dxj / (1 - r2dxj)
    if r2dz >= 1:
        return np.nan, np.nan, np.nan, np.nan
    r2zxj = kd * r2dxj ** 2 / ((1 - kd * r2dxj) * (1 - r2dxj))
    r2yz = min(((np.sqrt(ky) + np.sqrt(r2zxj)) / np.sqrt(1 - r2zxj)) ** 2 * r2yxj / (1 - r2yxj), 1)
    bias = np.sqrt(r2yz * r2dz / (1 - r2dz)) * sd_ratio
    se_adj = se * np.sqrt((1 - r2yz) / (1 - r2dz) * dof / (dof - 1))
    return r2dz, r2yz, beta - bias, (beta - bias) / se_adj


for name, r in bench.items():
    r2dxj = (r["rss_D"] - main["rss_D"]) / r["rss_D"]
    r2yxj = (r["rss_y_DX"] - main["rss_y_DX"]) / r["rss_y_DX"]
    rows.append({"block": "benchmark", "item": name, "k": 0, "r2_index": r2dxj, "r2_outcome": r2yxj,
                 "beta_without": r["beta"],
                 "note": "observed partial R2 (k = 0 row); beta_without = main model without this group"})
    for k in (1, 2, 3):
        r2dz, r2yz, b_adj, t_adj = bound(r2dxj, r2yxj, k, k)
        rows.append({"block": "benchmark", "item": name, "k": k, "r2_index": r2dz, "r2_outcome": r2yz,
                     "value": b_adj, "t_adjusted": t_adj})
    # strength k (same for index and outcome) at which beta reaches 0
    kmax = 0.999 * (1 - r2dxj) / r2dxj                   # bound() needs r2dz < 1
    g = lambda k: bound(r2dxj, r2yxj, k, k)[2]
    k0 = brentq(g, 1e-6, kmax) if g(kmax) < 0 else np.inf
    rows.append({"block": "benchmark", "item": name, "k": k0, "value": 0.0, "note": "k at which beta = 0"})
    log(f"benchmark {name}: R2 index {r2dxj:.4f}, R2 outcome {r2yxj:.5f}, k for beta = 0: {k0:.1f}")

# --- 2. Oster -----------------------------------------------------------------------------------------------
short = fits["Berman design"].rss()
tss = ((y - y.mean()) ** 2).sum()
yc = Y - Y.mean(axis=1, keepdims=True)
tss_cell = (yc ** 2).sum()                           # variance left after cell fixed effects
for label, base in [("R2 (all variation)", tss), ("R2 net of cell fixed effects", tss_cell)]:
    r0, r1 = 1 - short["rss_y_DX"] / base, 1 - main["rss_y_DX"] / base
    for mult in (1.3, 2.0):
        rmax = min(mult * r1, 1)
        ratio = (rmax - r1) / (r1 - r0)
        rows += [
            {"block": "Oster", "item": label, "rmax_rule": f"{mult} x R2 long", "r2_short": r0, "r2_long": r1,
             "rmax": rmax, "beta_short": short["beta"], "beta_long": main["beta"],
             "beta_star_delta1": main["beta"] - (short["beta"] - main["beta"]) * ratio,
             "delta_beta0": main["beta"] / ((short["beta"] - main["beta"]) * ratio)},
        ]
    log(f"Oster, {label}: R2 short {r0:.4f}, long {r1:.4f}, beta short {short['beta']:.3f}, long {main['beta']:.3f}")

out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
log(f"saved {OUT}")
print(out.to_string())
