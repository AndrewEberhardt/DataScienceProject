"""Sample and design of the MAIN model (notebook 4, section 14, step 4 of the controls ladder), shared by the
permutation and sensitivity scripts.

    asinh(loss) ~ lnP + i(year, pa2000) + i(year, lcattle) + i(year, avg_suit) | cell_id + province x year + forest decile x year

Rows are ordered cell, then year (balanced panel, 2001-2025). Run the scripts from the repository root.
"""
import os
import time

import numpy as np
import pandas as pd
from pyfixest.estimation import demean as fe_demean

DATA = "data/processed/"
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
CONTROLS = ["pa2000", "lcattle", "avg_suit"]          # characteristics of 2000, each x year (ref 2001)
_t0 = time.time()


def log(msg):
    print(f"[{time.time() - _t0:7.0f} s] {msg}", flush=True)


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


def load():
    """Cells of the main sample, suitability shares (n x 13), real prices (T x 13, base 100 in 2000)
    and the outcome asinh(lost pixels) as an n x T array. Same construction as notebook 4."""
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

    c = (cells.merge(pd.read_csv(DATA + "grid_protected.csv.gz")[["cell_id", "pa2000"]], on="cell_id", how="left")
              .merge(pd.read_csv(DATA + "grid_cattle.csv.gz"), on="cell_id", how="left"))
    c["lcattle"] = np.log1p(c.cattle2000)
    c["avg_suit"] = c[CROPS_13].mean(axis=1)
    c["fdec"] = pd.qcut(c.forest25_px, 10, labels=False) + 1    # deciles on all cells, as in the notebook
    c = c.dropna(subset=["lcattle", "pa2000", "gid_1"]).reset_index(drop=True)
    S = c[CROPS_13].to_numpy(float)
    tot = S.sum(axis=1, keepdims=True)
    ok = tot[:, 0] > 0                                           # cells where the index exists
    c, alpha = c[ok].reset_index(drop=True), S[ok] / tot[ok]
    Y = np.arcsinh(c[[f"loss25_{y}" for y in YEARS]].to_numpy(float))
    log(f"sample: {len(c):,} cells x {T} years = {len(c) * T:,} rows")
    return c, alpha, P.loc[YEARS, CROPS_13].to_numpy(), Y


def fe_codes(c):
    """Integer codes (one per row) of the fixed effects used by the main model and its variants."""
    n = len(c)
    yr = np.tile(np.arange(T), n)
    return {
        "cell": np.repeat(np.arange(n), T),
        "province x year": np.repeat(pd.factorize(c.gid_1)[0], T) * T + yr,
        "country x year": np.repeat(pd.factorize(c.iso3)[0], T) * T + yr,
        "forest decile x year": np.repeat(c.fdec.to_numpy(int), T) * T + yr,
    }, yr


def demeaner(codes, names):
    """Function that removes the fixed effects `names` from the columns of a (rows x k) array."""
    flist = np.column_stack([codes[k] for k in names]).astype(np.uint64)
    w = np.ones(len(flist))

    def dm(M):
        r, conv = fe_demean(np.ascontiguousarray(M, dtype=np.float64), flist, w, tol=1e-8, maxiter=10000)
        if not conv:
            log(f"WARNING: demeaning with {names} did not converge")
        return r
    return dm


def partial_out(dm, Zc, yr, vectors, batch=8):
    """Partial out the fixed effects (dm) from `vectors` (dict name -> rows) and from the controls
    z_k x 1[year = t] (k columns of Zc, t = 2002..2025). Returns the demeaned vectors, their products with
    the controls (Z'v_d, ordered k then t) and G = Z'Z_d. Z'v is computed without building Z (n x T reshape)."""
    n = Zc.shape[0]

    def Zt(v):
        return (Zc.T @ v.reshape(n, T))[:, 1:].ravel()

    vd = dict(zip(vectors, dm(np.column_stack(list(vectors.values()))).T))
    zv = {k: Zt(v) for k, v in vd.items()}
    cols = [(k, t) for k in range(Zc.shape[1]) for t in range(1, T)]
    G = np.zeros((len(cols), len(cols)))
    for i in range(0, len(cols), batch):
        chunk = cols[i:i + batch]
        Zb = np.zeros((n * T, len(chunk)))
        for j, (k, t) in enumerate(chunk):
            Zb[yr == t, j] = Zc[:, k]
        Zb = dm(Zb)
        for j in range(len(chunk)):
            G[:, i + j] = Zt(Zb[:, j])
    return vd, zv, (G + G.T) / 2, Zt

def panel(c, alpha, prices, Y, extra=()):
    """Long panel (cell, year) of the main sample for pyfixest: asinh outcome y, pixel count loss, log index lnP,
    0.5 degree block (cluster), country x year (ct), province x year (pt), forest decile x year (fy), the controls
    of 2000, a time trend t, and the columns `extra` of c."""
    n = len(c)
    rep = lambda v: np.repeat(np.asarray(v), T)
    yr = np.tile(YEARS, n)
    loss = c[[f"loss25_{y}" for y in YEARS]].to_numpy(float).ravel()
    d = pd.DataFrame({
        "cell_id": rep(c.cell_id), "year": yr, "y": Y.ravel().astype(np.float32), "loss": loss,
        "lnP": np.log(alpha @ prices.T).ravel().astype(np.float32),
        "block": rep((c.row // 6) * 720 + c.col // 6),
        "ct": rep(pd.factorize(c.iso3)[0]).astype(np.int64) * 10000 + yr,
        "pt": rep(pd.factorize(c.gid_1)[0]).astype(np.int64) * 10000 + yr,
        "fy": rep(c.fdec).astype(np.int64) * 10000 + yr,
        "t": (yr - 2000).astype(np.float32),
    })
    for k in list(CONTROLS) + list(extra):
        d[k] = rep(c[k]).astype(np.float32)
    return d
