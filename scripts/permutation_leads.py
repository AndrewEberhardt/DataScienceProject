"""Permutation test of the lags and leads of the MAIN model (Adao, Kolesar and Morales 2019).

With the indices of t-2 ... t+2 together (scripts/leads_diagnostic.py, 2003-2023), the coefficients are 0.58,
-0.16, 0.51, 0.01, 0.49: the index of t+2 "predicts" today's deforestation as much as the index of t. All the
variation comes from 13 world price series, so block-clustered SEs can overstate precision. Here the 13 price
series are shuffled across crops (same suitability weights, cells, fixed effects and controls), the five indices
rebuilt and the five coefficients re-estimated. p-value of each coefficient: share of draws with |beta| at least
as large as the true one. If t passes and t+2 does not, the lead is a chance alignment of a few price series.

Fast: Frisch-Waugh-Lovell. y and the 60 controls (3 characteristics x 20 years, ref 2003) are demeaned once;
each draw demeans the 5 indices and removes the controls with G = Z'Z and Z'v (computed without building Z).
Output: data/processed/results/permutation_leads_9km.csv (first row: true betas). Resumable.
Run from the repository root:  python scripts/permutation_leads.py [n_draws]   (default 200)
                               python scripts/permutation_leads.py loo        (leave one crop out, 2 min)
"""
import sys
import time

import numpy as np
import pandas as pd
from pyfixest.estimation import demean as fe_demean

from main_model_data import CONTROLS, T, YEARS, load, log

N_DRAWS = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "loo" else 200
OUT = "data/processed/results/permutation_leads_9km.csv"
K = [-2, -1, 0, 1, 2]
TERMS = ["t-2", "t-1", "t", "t+1", "t+2"]
Y0, Y1 = YEARS.index(2003), YEARS.index(2023)          # window where t-2 and t+2 exist
T2 = Y1 - Y0 + 1

c, alpha, prices, Y = load()
n = len(c)
N2 = n * T2
yr2 = np.tile(np.arange(T2), n)
codes = np.column_stack([
    np.repeat(np.arange(n), T2),                                            # cell
    np.repeat(pd.factorize(c.gid_1)[0], T2) * T2 + yr2,                     # province x year
    np.repeat(c.fdec.to_numpy(int), T2) * T2 + yr2,                         # forest decile x year
]).astype(np.uint64)
w = np.ones(N2)


def dm(M):
    r, conv = fe_demean(np.ascontiguousarray(M, dtype=np.float64), codes, w, tol=1e-8, maxiter=10000)
    if not conv:
        log("WARNING: demeaning did not converge")
    return r


Zc = c[CONTROLS].to_numpy(float)


def Zt(v):
    """Z'v for the controls z_k x 1[year = t], t = 2004..2023 (2003 is the reference), without building Z."""
    return (Zc.T @ v.reshape(n, T2))[:, 1:].ravel()


cols = [(k, t) for k in range(Zc.shape[1]) for t in range(1, T2)]
G = np.zeros((len(cols), len(cols)))
for i in range(0, len(cols), 8):
    chunk = cols[i:i + 8]
    Zb = np.zeros((N2, len(chunk)))
    for j, (k, t) in enumerate(chunk):
        Zb[yr2 == t, j] = Zc[:, k]
    Zb = dm(Zb)
    for j in range(len(chunk)):
        G[:, i + j] = Zt(Zb[:, j])
G = (G + G.T) / 2
Ginv = np.linalg.inv(G)
yd = dm(Y[:, Y0:Y1 + 1].ravel()[:, None])[:, 0]
zy = Zt(yd)
log(f"setup done: {n:,} cells x {T2} years, {len(cols)} controls")


def betas(pr):
    lnP = np.log(alpha @ pr.T)                                  # n x 25
    D = np.column_stack([lnP[:, Y0 + k:Y1 + 1 + k].ravel() for k in K])
    Dd = dm(D)
    ZD = np.column_stack([Zt(Dd[:, j]) for j in range(len(K))])
    A = Dd.T @ Dd - ZD.T @ Ginv @ ZD
    b = Dd.T @ yd - ZD.T @ Ginv @ zy
    return np.linalg.solve(A, b)


if len(sys.argv) > 1 and sys.argv[1] == "loo":                  # leave one crop out: which crop drives the leads?
    from main_model_data import CROPS_13
    rows = [["all 13 crops", *betas(prices)]]
    full_alpha = alpha.copy()
    for j, crop in enumerate(CROPS_13):
        keep = [i for i in range(13) if i != j]
        S = full_alpha[:, keep]
        tot = S.sum(axis=1, keepdims=True)
        ok = tot[:, 0] > 0
        alpha = np.where(ok[:, None], S / np.where(tot > 0, tot, 1), 1 / 12)   # cells only suitable for that crop: flat
        rows.append([f"without {crop}", *betas(prices[:, keep])])
        log(f"without {crop:10s}: " + ", ".join(f"{t} {v:.3f}" for t, v in zip(TERMS, rows[-1][1:])))
    alpha = full_alpha
    pd.DataFrame(rows, columns=["model", *TERMS]).to_csv("data/processed/results/leads_leave_one_out_9km.csv", index=False)
    sys.exit(0)

try:
    done = pd.read_csv(OUT)[TERMS].to_numpy().tolist()
    log(f"resuming: {len(done) - 1} draws already done")
except FileNotFoundError:
    t0 = time.time()
    done = [betas(prices).tolist()]
    log("true betas " + ", ".join(f"{t} {b:.3f}" for t, b in zip(TERMS, done[0]))
        + f" (leads_diagnostic: 0.579, -0.157, 0.506, 0.011, 0.487) [{time.time() - t0:.0f} s]")
rng = np.random.default_rng(0)
perms = [rng.permutation(13) for _ in range(N_DRAWS)]           # same sequence on every run
for i in range(len(done) - 1, N_DRAWS):
    t0 = time.time()
    done.append(betas(prices[:, perms[i]]).tolist())
    pd.DataFrame(done, columns=TERMS).to_csv(OUT, index=False)
    arr = np.abs(np.array(done))
    p = (arr[1:] >= arr[0]).mean(axis=0)
    if (i + 1) % 10 == 0 or i < 2:
        log(f"draw {i + 1:3d} [{time.time() - t0:.0f} s]; p so far " + ", ".join(f"{t} {q:.3f}" for t, q in zip(TERMS, p)))
log("done")
