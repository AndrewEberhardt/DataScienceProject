"""Why PPML and not log(y + c): the MAIN model (asinh OLS 0.37) re-estimated with other transformations of the
outcome, as the professor suggested (log(y + 0.0001)).

With 31% of cell-years at zero, any log(y + c) or asinh(y) gives a coefficient that depends on the constant c and
on the unit of y (Chen and Roth 2024, QJE): changing the unit is the same as changing c. Here y is the tree cover
loss of a cell in pixels (30 m), in hectares and in square metres (pixels x pixel area of the cell). PPML does not
depend on the unit: a cell-specific unit (pixel area) is a cell constant, absorbed by the cell fixed effect in the
exponential model, so its coefficient is the same in pixels, hectares or m2 (0.37 on all cells).

Same sample, fixed effects (cell, province x year, forest decile x year) and controls (protected share, ln cattle,
average suitability, each x year) as the main model; SE clustered by 0.5 degree block.
Output: data/processed/results/log_constant_9km.csv. Run from the repository root (about 20 minutes).
"""
import time
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import load, log, panel

warnings.filterwarnings("ignore", category=UserWarning)
OUT = "data/processed/results/log_constant_9km.csv"
CTRL = "i(year, pa2000, ref=2001) + i(year, lcattle, ref=2001) + i(year, avg_suit, ref=2001)"

c, alpha, prices, Y = load()
d = panel(c, alpha, prices, Y, extra=("pixel_area_ha",))
px = d.loss.to_numpy()
ha = px * d.pixel_area_ha.to_numpy()
m2 = ha * 1e4
log(f"zeros: {(px == 0).mean():.1%}; median positive loss {np.median(px[px > 0]):.0f} pixels, "
    f"{np.median(ha[px > 0]):.1f} ha")

OUTCOMES = [  # (label, unit, transformation, values)
    ("asinh(y)", "pixels", "asinh", np.arcsinh(px)),
    ("asinh(y)", "hectares", "asinh", np.arcsinh(ha)),
    ("asinh(y)", "square metres", "asinh", np.arcsinh(m2)),
    ("log(y + 1)", "pixels", "log(y + c)", np.log(px + 1)),
    ("log(y + 0.01)", "pixels", "log(y + c)", np.log(px + 0.01)),
    ("log(y + 0.0001)", "pixels", "log(y + c)", np.log(px + 0.0001)),
    ("log(y + 1)", "hectares", "log(y + c)", np.log(ha + 1)),
    ("log(y), zeros dropped", "any unit", "log(y), y > 0", np.where(px > 0, np.log(np.where(px > 0, px, 1)), np.nan)),
]
rows = []
for label, unit, kind, v in OUTCOMES:
    t0 = time.time()
    d["yy"] = v.astype(np.float64)
    fit = pf.feols(f"yy ~ lnP + {CTRL} | cell_id + pt + fy", d, vcov={"CRV1": "block"}, lean=True)
    t = fit.tidy().loc["lnP"]
    # what moving from 0 to 1 pixel is worth, in the units of the outcome (the zero "jump")
    one = {"pixels": 1.0, "hectares": np.median(d.pixel_area_ha), "square metres": 1e4 * np.median(d.pixel_area_ha)}.get(unit)
    if kind == "asinh":
        jump = np.arcsinh(one)
    elif kind == "log(y + c)":
        cst = float(label.split("+ ")[1].rstrip(")"))
        jump = np.log(one + cst) - np.log(cst)
    else:
        jump = np.nan
    rows.append({"outcome": label, "unit": unit, "kind": kind, "beta": t.Estimate, "se": t["Std. Error"],
                 "N": fit._N, "jump_0_to_1_pixel": jump})
    log(f"{label:24s} {unit:14s} beta {t.Estimate:7.3f} ({t['Std. Error']:.3f}), 0 -> 1 pixel = {jump:5.2f}, "
        f"{time.time() - t0:.0f} s")
    pd.DataFrame(rows).to_csv(OUT, index=False)
log("done")
