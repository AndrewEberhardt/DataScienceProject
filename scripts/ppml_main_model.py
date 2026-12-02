"""PPML (Poisson pseudo-maximum likelihood) for the controls ladder: the outcome is the number of lost pixels,
zeros included, and the coefficient of ln(price index) is an elasticity. This answers the "log-log" question
without dropping the 36% of cell-years with no loss, and avoids the unit dependence of asinh with many zeros
(Chen and Roth 2024, QJE). The asinh OLS models of notebook 4 stay the main specification (as Berman et al.).

Specifications (same sample as the main model, 9 km, 2001-2025, 13 crops; SE clustered by 0.5 degree block),
numbered as the controls ladder of notebook 4 (section 14):
  1. Berman design: cell + country x year
  2. + forest decile x year
  3. + characteristics of 2000 x year (share protected, ln cattle, average suitability)
  4. Main model: province x year instead of country x year
  5b. + a linear trend for each 0.5 degree block (lower end). Cell-specific trends (step 5 in OLS) do not
      converge in PPML (more than 1 hour on 20% of the cells, 02.12.2026): block trends are the closest feasible.
Cells with no loss in any year are dropped by the cell fixed effect (they carry no information in PPML).

Memory: on all 454,172 cells, specification 4 needs more than 40 GB (pyfixest keeps several copies of the 72
controls in the IRLS loop), so it is run on a random sample of cells (default 20%, about 9 GB). Sampling cells
keeps the estimate unbiased; only the standard error grows. Specification 1 on all cells: 0.813 (0.073).

Output: data/processed/results/ppml_ladder_9km.csv. Run from the repository root.
    python scripts/ppml_main_model.py              20% of the cells (seed 0)
    python scripts/ppml_main_model.py 0.2 1        20% of the cells, seed 1 (stability check, appended)
    python scripts/ppml_main_model.py 0.2 0 2,3,5b  only these specifications (others kept in the file)
    python scripts/ppml_main_model.py test 0.03    3% of the cells, nothing saved (syntax and timing check)
"""
import sys
import time
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import load, log, panel

OUT = "data/processed/results/ppml_ladder_9km.csv"
warnings.filterwarnings("ignore", category=UserWarning)     # singletons, separation, collinear year dummies
CTRL = " + i(year, pa2000, ref=2001) + i(year, lcattle, ref=2001) + i(year, avg_suit, ref=2001)"
SPECS = {"1": ("1. Cell + country x year FE", "", "cell_id + ct"),
         "2": ("2. + forest 2000 deciles x year", "", "cell_id + ct + fy"),
         "3": ("3. + protected, cattle, suitability x year", CTRL, "cell_id + ct + fy"),
         "4": ("4. Province x year FE (with 2 and 3)", CTRL, "cell_id + pt + fy"),
         "5b": ("5b. + block trends (0.5 degree)", CTRL, "cell_id + block[t] + pt + fy")}
TEST = len(sys.argv) > 1 and sys.argv[1] == "test"
FRAC = float(sys.argv[2] if TEST else (sys.argv[1] if len(sys.argv) > 1 else 0.2))
SEED = int(sys.argv[2]) if not TEST and len(sys.argv) > 2 else 0
RUN = sys.argv[3].split(",") if len(sys.argv) > 3 else list(SPECS)          # e.g. "2,3,5b"

c, alpha, prices, Y = load()
if FRAC < 1:
    keep = np.random.default_rng(SEED).random(len(c)) < FRAC
    c, alpha, Y = c[keep].reset_index(drop=True), alpha[keep], Y[keep]
log(f"{len(c):,} cells ({FRAC:.0%} sample, seed {SEED})")
d = panel(c, alpha, prices, Y)
log(f"panel: {len(d):,} rows, {(d.loss == 0).mean():.1%} zeros")

rows = []
for name, ctrl, fe in [SPECS[k] for k in RUN]:
    t0 = time.time()
    try:
        # cell trends converge slowly in the demeaning step: allow more iterations
        fit = pf.fepois(f"loss ~ lnP{ctrl} | {fe}", d, vcov={"CRV1": "block"}, lean=True,
                        demeaner=pf.LsmrDemeaner(fixef_maxiter=20000 if "[t]" in fe else 1000))
    except Exception as e:                                         # e.g. varying slopes not supported in fepois
        log(f"{name}: FAILED ({type(e).__name__}: {str(e)[:200]})")
        continue
    t = fit.tidy().reset_index().rename(columns={"Coefficient": "term"})
    t = t[t.term == "lnP"]
    t.insert(0, "model", name)
    t["N"] = fit._N
    t["sample"], t["seed"] = FRAC, SEED
    rows.append(t)
    log(f"{name:40s} elasticity {t.Estimate.iloc[0]:.3f} ({t['Std. Error'].iloc[0]:.3f}), N {fit._N:,}, "
        f"{time.time() - t0:.0f} s")
    if not TEST:                                                   # saved as it goes, other seeds kept
        new = pd.concat(rows, ignore_index=True)
        try:
            old = pd.read_csv(OUT)
            same = (old["sample"] == FRAC) & (old.seed == SEED) & old.model.isin(new.model)
            new = pd.concat([old[~same], new], ignore_index=True).sort_values(["sample", "seed", "model"])
        except FileNotFoundError:
            pass
        new.to_csv(OUT, index=False)
log("done")
