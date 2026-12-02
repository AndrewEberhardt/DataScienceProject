"""Heterogeneity of the MAIN model (asinh OLS, cell + province x year + forest decile x year FE, controls of 2000 x
year, SE clustered by 0.5 degree block): a separate price effect for each group, and for each group the lead test.

Groups:
  region   Latin America & Caribbean / Africa / Asia-Pacific (Natural Earth continent field, shock_panel.csv)
  forest   tree cover in 2000: low (deciles 1-3), middle (4-7), high (8-10); Berman et al.'s main heterogeneity
  period   2001-2012 / 2013-2025 (by the year of the outcome)

For each grouping, two regressions:
  effect   y ~ lnP x group                                   (2001-2025)
  leads    y ~ lnP x group + lnP(t+1) x group + lnP(t+2) x group   (2001-2023, so that t+2 exists)
In the main model the index of t+2 predicts today's deforestation as much as the index of t (0.43 vs 0.44): the
lead per group shows where this problem is concentrated. A difference between groups can come from a different
effect or from a different bias; groups with an effect and no lead are the more credible ones.

Output: data/processed/results/heterogeneity_9km.csv. Run from the repository root (about 15 minutes).
"""
import time
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from main_model_data import T, load, log, panel

warnings.filterwarnings("ignore", category=UserWarning)
OUT = "data/processed/results/heterogeneity_9km.csv"
CTRL = "i(year, pa2000, ref=2001) + i(year, lcattle, ref=2001) + i(year, avg_suit, ref=2001)"
FE = "cell_id + pt + fy"

c, alpha, prices, Y = load()
region = pd.read_csv("data/processed/shock_panel.csv")[["iso3", "region"]].drop_duplicates().set_index("iso3").region
c["region"] = c.iso3.map(region)
assert c.region.notna().all(), "countries without region"
c["forest"] = np.select([c.fdec <= 3, c.fdec <= 7], ["low (deciles 1-3)", "middle (4-7)"], "high (8-10)")
d = panel(c, alpha, prices, Y, extra=())
d["region"] = np.repeat(c.region.to_numpy(), T)
d["forest"] = np.repeat(c.forest.to_numpy(), T)
d["period"] = np.where(d.year <= 2012, "2001-2012", "2013-2025")
n = len(c)
L = d.lnP.to_numpy(np.float64).reshape(n, T)
for k in (1, 2):
    f = np.full_like(L, np.nan)
    f[:, :-k] = L[:, k:]
    d[f"lnP_f{k}"] = f.ravel()
loss_ha = d.loss.to_numpy() * np.repeat(c.pixel_area_ha.to_numpy(), T)

rows = []
for g in ["region", "forest", "period"]:
    share = pd.Series(loss_ha).groupby(d[g].to_numpy()).sum() / loss_ha.sum()
    cells = pd.Series(np.repeat(1, len(d))).groupby(d[g].to_numpy()).sum() / len(d)
    for kind, data, fml in [
        ("effect", d, f"y ~ i({g}, lnP) + {CTRL} | {FE}"),
        ("leads", d[d.year <= 2023], f"y ~ i({g}, lnP) + i({g}, lnP_f1) + i({g}, lnP_f2) + {CTRL} | {FE}"),
    ]:
        t0 = time.time()
        fit = pf.feols(fml, data, vcov={"CRV1": "block"}, lean=True)
        t = fit.tidy().reset_index().rename(columns={"Coefficient": "term"})
        t = t[t.term.str.contains("lnP")]
        for _, r in t.iterrows():
            # term looks like "region::Africa:lnP_f2"
            level = r.term.split("::")[1].rsplit(":", 1)[0]
            var = r.term.rsplit(":", 1)[1]
            rows.append({"grouping": g, "regression": kind, "group": level,
                         "index": {"lnP": "t", "lnP_f1": "t+1", "lnP_f2": "t+2"}[var],
                         "estimate": r.Estimate, "se": r["Std. Error"], "p": r["Pr(>|t|)"],
                         "share_of_rows": cells.get(level, np.nan), "share_of_loss": share.get(level, np.nan)})
        log(f"{g:7s} {kind:7s} [{time.time() - t0:.0f} s]")
        pd.DataFrame(rows).to_csv(OUT, index=False)
out = pd.DataFrame(rows)
print(out.pivot_table(index=["grouping", "group"], columns=["regression", "index"], values="estimate").round(3).to_string())
log("done")
