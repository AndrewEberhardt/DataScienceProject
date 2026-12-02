"""Permutation test of crop prices for the MAIN model (notebook 4, section 14, step 4 of the controls ladder).

    asinh(loss) ~ lnP + i(year, pa2000) + i(year, lcattle) + i(year, avg_suit) | cell_id + province x year + forest decile x year

The price series of the 13 crops are shuffled across crops (same cells, same suitability weights, same outcome),
the index is rebuilt and beta re-estimated. Fast version via Frisch-Waugh-Lovell: the outcome and the 72 controls
(3 characteristics x 24 years) are demeaned once; each draw only demeans the new index.

    beta = (x_d'y_d - b' G^-1 a) / (x_d'x_d - b' G^-1 b),  a = Z'y_d, b = Z'x_d, G = Z'Z_d

Output: data/processed/results/permutation_main_9km.csv (first row: true beta, then the draws).
Run from the repository root:  python scripts/permutation_main_model.py [n_perm]
"""
import os
import sys
import time

import numpy as np
import pandas as pd
from pyfixest.estimation import demean as fe_demean

N_PERM = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
BATCH = 8
SEED = 0
DATA = "data/processed/"
OUT = DATA + "results/permutation_main_9km.csv"
PROV_CACHE = os.environ.get("PROV_CACHE", "data/processed/grid_provinces.csv.gz")

CROPS = {
    "banana": ["Banana, US"], "cocoa": ["Cocoa"], "coconut": ["Coconut oil"],
    "coffee": ["Coffee, Arabica", "Coffee, Robusta"], "cotton": ["Cotton, A Index"], "maize": ["Maize"],
    "oil palm": ["Palm oil"], "rice": ["Rice, Thai 5%"], "soybean": ["Soybeans"], "sugarcane": ["Sugar, world"],
    "tea": ["Tea, avg 3 auctions"], "tobacco": ["Tobacco, US import u.v."], "wheat": ["Wheat, US HRW"],
    "barley": ["Barley"], "sorghum": ["Sorghum"],
}
CROPS_13, CROPS_15 = list(CROPS)[:13], list(CROPS)
YEARS = list(range(2001, 2026))
T = len(YEARS)
t0 = time.time()


def log(msg):
    print(f"[{time.time() - t0:7.0f} s] {msg}", flush=True)


def assign_provinces(cells):
    """Same rule as notebook 4: GADM 4.1 level-1 province containing the cell center, else the nearest
    province of the cell's country. Reads the local GADM files."""
    import geopandas as gpd
    gid = pd.Series(index=cells.index, dtype=object)
    for iso in sorted(cells.iso3.unique()):
        g = gpd.read_file(f"/vsizip/data/raw/gadm/gadm41_{iso}_1.json.zip/gadm41_{iso}_1.json")
        g = g[["GID_1", "geometry"]].set_crs(4326, allow_override=True)
        g["geometry"] = g.geometry.make_valid()
        c = cells[cells.iso3 == iso]
        pts = gpd.GeoDataFrame(index=c.index, geometry=gpd.points_from_xy(c.lon, c.lat), crs=4326)
        hit = gpd.sjoin(pts, g, predicate="within", how="left")
        hit = hit[~hit.index.duplicated()].GID_1
        miss = hit.index[hit.isna()]
        if len(miss):
            near = gpd.sjoin_nearest(pts.loc[miss].to_crs("ESRI:54034"), g.to_crs("ESRI:54034"), how="left")
            hit.loc[miss] = near[~near.index.duplicated()].GID_1
        gid[c.index] = hit
    return gid


# --- Data (same construction as notebook 4, sections 2 and 14) --------------------------------------------
cells = pd.read_csv(DATA + "grid_cells.csv.gz")
suit = pd.read_csv(DATA + "grid_suitability.csv.gz")
suit.columns = ["cell_id"] + CROPS_15
cells = cells.merge(suit, on="cell_id", how="left")
prices = pd.read_csv(DATA + "commodity_prices_annual.csv")
P = pd.DataFrame({c: prices[prices.commodity.isin(s)].groupby("year").price_real.mean() for c, s in CROPS.items()})
P = 100 * P / P.loc[2000]

if os.path.exists(PROV_CACHE):
    cells = cells.merge(pd.read_csv(PROV_CACHE), on="cell_id", how="left")
else:
    log("assigning provinces (GADM 4.1 level 1)")
    cells["gid_1"] = assign_provinces(cells)
    cells[["cell_id", "gid_1"]].to_csv(PROV_CACHE, index=False)
log(f"{len(cells):,} cells, {cells.gid_1.nunique():,} provinces")

c = (cells.merge(pd.read_csv(DATA + "grid_protected.csv.gz")[["cell_id", "pa2000"]], on="cell_id", how="left")
          .merge(pd.read_csv(DATA + "grid_cattle.csv.gz"), on="cell_id", how="left"))
c["lcattle"] = np.log1p(c.cattle2000)
c["avg_suit"] = c[CROPS_13].mean(axis=1)
c["fdec"] = pd.qcut(c.forest25_px, 10, labels=False) + 1        # deciles on all cells, as in the notebook
c = c.dropna(subset=["lcattle", "pa2000", "gid_1"]).reset_index(drop=True)
S = c[CROPS_13].to_numpy(float)
tot = S.sum(axis=1, keepdims=True)
ok = tot[:, 0] > 0                                               # cells where the index exists (to_long dropna)
c, alpha = c[ok].reset_index(drop=True), S[ok] / tot[ok]
n = len(c)
log(f"sample: {n:,} cells x {T} years = {n * T:,} rows")

# Fixed effects: cell, province x year, forest decile x year (rows ordered cell, then year)
yr = np.tile(np.arange(T), n)
cell = np.repeat(np.arange(n), T)
prov = np.repeat(pd.factorize(c.gid_1)[0], T)
fdec = np.repeat(c.fdec.to_numpy(int), T)
flist = np.c_[cell, prov * T + yr, fdec * T + yr].astype(np.uint64)
w = np.ones(n * T)


def dm(M):
    """Demean the columns of M (rows x k) with the three fixed effects."""
    r, conv = fe_demean(np.ascontiguousarray(M, dtype=np.float64), flist, w, tol=1e-8, maxiter=10000)
    if not conv:
        log("WARNING: demeaning did not converge")
    return r


Zc = c[["pa2000", "lcattle", "avg_suit"]].to_numpy(float)       # n x 3


def Zt(v):
    """Z'v for a demeaned column v (n*T): controls are z_k x 1[year = t], t = 2002..2025 (ref 2001)."""
    return (Zc.T @ v.reshape(n, T))[:, 1:].ravel()               # 72


# --- Partial out the fixed effects from the outcome and the 72 controls (once) -----------------------------
y = np.arcsinh(c[[f"loss25_{yy}" for yy in YEARS]].to_numpy(float)).ravel()
y_d = dm(y[:, None])[:, 0]
a = Zt(y_d)
cols = [(k, t) for k in range(3) for t in range(1, T)]
G = np.zeros((len(cols), len(cols)))
for i in range(0, len(cols), BATCH):
    chunk = cols[i:i + BATCH]
    Zb = np.zeros((n * T, len(chunk)))
    for j, (k, t) in enumerate(chunk):
        Zb[yr == t, j] = Zc[:, k]
    Zb = dm(Zb)
    for j in range(len(chunk)):
        G[:, i + j] = Zt(Zb[:, j])
    del Zb
G = (G + G.T) / 2
Gi_a = np.linalg.solve(G, a)
log("fixed effects and controls partialled out")

prices = P.loc[YEARS, CROPS_13].to_numpy()                       # T x 13


def betas(price_sets):
    """Beta of the main model for several price tables (each T x 13), one demeaning call for all of them."""
    X = np.column_stack([np.log(alpha @ pr.T).ravel() for pr in price_sets])
    Xd = dm(X)
    out = []
    for j in range(Xd.shape[1]):
        x = Xd[:, j]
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
    pd.DataFrame({"beta": np.r_[b0, draws]}).to_csv(OUT, index=False)   # saved as it goes
    d = np.abs(np.array(draws))
    log(f"{len(draws):4d} draws, p = {(d >= abs(b0)).mean():.3f}, 95th pct |beta| = {np.percentile(d, 95):.3f}")

log(f"done: true beta {b0:.4f}, permutation p = {(np.abs(draws) >= abs(b0)).mean():.4f}")
