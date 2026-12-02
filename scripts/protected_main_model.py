"""Do protected areas dampen the effect of crop prices? Section 11 of notebook 4, rerun with the MAIN model
(province x year and forest decile x year fixed effects, characteristics of 2000 x year) instead of the Berman
design (cell + country x year). Same six specifications, plus strict and other protection together: interaction of the log price index with the share of
the cell protected before 2001 (WDPA, `scripts/build_protected_areas.py`).

The main model already controls for the share protected in 2000 x year, so the interaction measures whether
protected cells respond less to price shocks, net of their own deforestation path. Location of protected areas
is not random: heterogeneity, not a causal effect of protection.

Output: data/processed/results/protected_areas_main.csv. Run from the repository root (about 20 min, 12 GB);
`python scripts/protected_main_model.py 6` reruns only specification 6 and keeps the others.
"""
import sys

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import CONTROLS, DATA, T, YEARS, load, log

OUT = "data/processed/results/protected_areas_main.csv"
CTRL = " + i(year, pa2000, ref=2001) + i(year, lcattle, ref=2001) + i(year, avg_suit, ref=2001)"
FE = "cell_id + pt + fy"

c, alpha, prices, Y = load()
pa = pd.read_csv(DATA + "grid_protected.csv.gz").set_index("cell_id").reindex(c.cell_id)
pa["pa_after"] = (pa.pa2025 - pa.pa2000 - pa.pa_noyear).clip(lower=0)          # protected during 2001-2025

n = len(c)
rep = lambda v: np.repeat(np.asarray(v), T)
yr = np.tile(YEARS, n)
d = pd.DataFrame({
    "cell_id": rep(c.cell_id), "year": yr, "y": Y.ravel().astype(np.float32),
    "lnP": np.log(alpha @ prices.T).ravel().astype(np.float32),
    "block": rep((c.row // 6) * 720 + c.col // 6),                             # 0.5 degree block: cluster
    "pt": rep(pd.factorize(c.gid_1)[0]).astype(np.int64) * 10000 + yr,
    "fdec": rep(c.fdec).astype(np.int32),
})
d["fy"] = d.fdec.astype(np.int64) * 10000 + yr
for k in CONTROLS:
    d[k] = rep(c[k]).astype(np.float32)
for k in ["pa2000_strict", "pa_after"]:
    d[k] = rep(pa[k].fillna(0)).astype(np.float32)
d["pa_bin"] = (d.pa2000 >= 0.5).astype(np.float32)
d["pa2000_other"] = (d.pa2000 - d.pa2000_strict).clip(lower=0)               # protected, not IUCN I-IV
log(f"panel built: {len(d):,} rows")

SPECS = [("Share protected by 2000", "lnP + lnP:pa2000", "lnP:pa2000"),
         ("Protected by 2000 (at least 50% of the cell)", "lnP + lnP:pa_bin", "lnP:pa_bin"),
         ("Share strictly protected (IUCN I-IV) by 2000", "lnP + lnP:pa2000_strict", "lnP:pa2000_strict"),
         ("Share protected by 2000, forest deciles x lnP", "i(fdec, lnP) + lnP:pa2000", "lnP:pa2000"),
         ("Share strictly protected, forest deciles x lnP", "i(fdec, lnP) + lnP:pa2000_strict", "lnP:pa2000_strict"),
         ("Share protected 2001-2025 (selection check)", "lnP + lnP:pa2000 + lnP:pa_after", "lnP:pa_after"),
         ("Strict and other protection by 2000, together", "lnP + lnP:pa2000_strict + lnP:pa2000_other",
          ["lnP:pa2000_strict", "lnP:pa2000_other"])]
# Optional argument: indices of the specifications to (re)run, e.g. "6"; their rows replace those in OUT
ONLY = [int(i) for i in sys.argv[1].split(",")] if len(sys.argv) > 1 else range(len(SPECS))
old = pd.read_csv(OUT) if len(sys.argv) > 1 else None
rows = []
for name, rhs, keep in [SPECS[i] for i in ONLY]:
    keep = [keep] if isinstance(keep, str) else keep
    fit = pf.feols(f"y ~ {rhs}{CTRL} | {FE}", d, vcov={"CRV1": "block"}, lean=True)
    t = fit.tidy().reset_index().rename(columns={"Coefficient": "term"})
    t = t[t.term.isin(keep + ["lnP"])]
    t.insert(0, "model", name)
    t["N"] = fit._N
    rows.append(t)
    r = t.set_index("term")
    log(f"{name:50s} " + ", ".join(f"{k}: {r.loc[k, 'Estimate']:.3f} ({r.loc[k, 'Std. Error']:.3f})" for k in keep)
        + (f", lnP {r.loc['lnP', 'Estimate']:.3f}" if "lnP" in r.index else ""))
    new = pd.concat(rows, ignore_index=True)
    if old is not None:                                                        # keep the other specifications
        new = pd.concat([old[~old.model.isin(new.model)], new], ignore_index=True)
        new["order"] = new.model.map({s[0]: i for i, s in enumerate(SPECS)})
        new = new.sort_values("order", kind="stable").drop(columns="order")
    new.to_csv(OUT, index=False)                                               # saved as it goes
log(f"saved {OUT}")
