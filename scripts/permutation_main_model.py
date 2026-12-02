"""Permutation test of crop prices for the MAIN model (notebook 4, section 14, step 4 of the controls ladder).

The price series of the 13 crops are shuffled across crops (same cells, same suitability weights, same outcome),
the index is rebuilt and beta re-estimated. Fast version via Frisch-Waugh-Lovell: the outcome and the 72 controls
(3 characteristics x 24 years) are demeaned once; each draw only demeans the new index.

    beta = (x_d'y_d - b' G^-1 a) / (x_d'x_d - b' G^-1 b),  a = Z'y_d, b = Z'x_d, G = Z'Z_d

Output: data/processed/results/permutation_main_9km.csv (first row: true beta, then the draws).
Run from the repository root:  python scripts/permutation_main_model.py [n_perm]
"""
import sys

import numpy as np
import pandas as pd

from main_model_data import CONTROLS, demeaner, fe_codes, load, log, partial_out

N_PERM = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
BATCH = 8
SEED = 0
OUT = "data/processed/results/permutation_main_9km.csv"

c, alpha, prices, Y = load()
codes, yr = fe_codes(c)
dm = demeaner(codes, ["cell", "province x year", "forest decile x year"])
vd, zv, G, Zt = partial_out(dm, c[CONTROLS].to_numpy(float), yr, {"y": Y.ravel()})
y_d, Gi_a = vd["y"], np.linalg.solve(G, zv["y"])
log("fixed effects and controls partialled out")


def betas(price_sets):
    """Beta of the main model for several price tables (each T x 13), one demeaning call for all of them."""
    Xd = dm(np.column_stack([np.log(alpha @ pr.T).ravel() for pr in price_sets]))
    out = []
    for x in Xd.T:
        b = Zt(x)
        out.append((x @ y_d - b @ Gi_a) / (x @ x - b @ np.linalg.solve(G, b)))
    return out


b0 = betas([prices])[0]
log(f"true beta {b0:.4f} (main model in controls_9km.csv: 0.3693)")

rng = np.random.default_rng(SEED)
perms = [rng.permutation(13) for _ in range(N_PERM)]
draws = []
for i in range(0, N_PERM, BATCH):
    draws += betas([prices[:, p] for p in perms[i:i + BATCH]])
    if len(sys.argv) < 3:                                               # any 2nd argument: dry run, no output
        pd.DataFrame({"beta": np.r_[b0, draws]}).to_csv(OUT, index=False)
    d = np.abs(np.array(draws))
    log(f"{len(draws):4d} draws, p = {(d >= abs(b0)).mean():.3f}, 95th pct |beta| = {np.percentile(d, 95):.3f}")

log(f"done: true beta {b0:.4f}, permutation p = {(np.abs(draws) >= abs(b0)).mean():.4f}")
