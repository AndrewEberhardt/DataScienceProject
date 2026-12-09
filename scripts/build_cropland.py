"""Share of cropland in each GADM 4.1 province (level 1) of the 62 sample countries, for the heterogeneity by
available agricultural land (professor's request, 09.12.2026).

Source: GAEZ v4 land cover, GLC-SHARE v1.1 cropland share (layer GLCSv11_02_5m.tif, percent of each 5 arc-minute
cell, about 2010), https://s3.eu-west-1.amazonaws.com/data.gaezdev.aws.fao.org/LR/lco/GLCSv11_02_5m.tif, kept outside
the repo in ~/Data/gaez_lco/. Same grid as the GAEZ suitability rasters and the Hansen cell aggregation.

The share is computed over ALL land of the province (every 5' cell whose center is in the province, area-weighted
by cos(latitude)), not only the forest cells of the sample: it measures how much farmland the province already has.

Output: data/processed/province_cropland.csv (gid_1, iso3, cropland_share in %, n_cells).
Run from the repository root (about 2 minutes).
"""
import os

import numpy as np
import pandas as pd
import rasterio
from rasterio import features

SRC = os.path.expanduser("~/Data/gaez_lco/GLCSv11_02_5m.tif")
OUT = "data/processed/province_cropland.csv"

r = rasterio.open(SRC)
crop = r.read(1).astype(np.float64)
import geopandas as gpd  # noqa: E402  (after the raster is read: importing it first crashes GDAL here)
lat = 90 - (np.arange(r.height) + 0.5) * r.transform.a
w_row = np.cos(np.deg2rad(lat))
isos = sorted(pd.read_csv("data/processed/shock_panel.csv").iso3.unique())

rows = []
for iso in isos:
    g = gpd.read_file(f"/vsizip/data/raw/gadm/gadm41_{iso}_1.json.zip/gadm41_{iso}_1.json")
    g["geometry"] = g.geometry.make_valid()
    minx, miny, maxx, maxy = g.total_bounds
    # window of the global grid around the country
    c0, c1 = int(np.floor((minx + 180) * 12)), int(np.ceil((maxx + 180) * 12))
    r0, r1 = int(np.floor((90 - maxy) * 12)), int(np.ceil((90 - miny) * 12))
    tr = rasterio.transform.from_origin(-180 + c0 / 12, 90 - r0 / 12, 1 / 12, 1 / 12)
    lab = features.rasterize(((geom, i + 1) for i, geom in enumerate(g.geometry)), out_shape=(r1 - r0, c1 - c0),
                             transform=tr, fill=0, dtype="int32")
    sub, w = crop[r0:r1, c0:c1], np.broadcast_to(w_row[r0:r1, None], lab.shape)
    for i, gid in enumerate(g.GID_1):
        m = lab == i + 1
        if m.any():
            rows.append({"gid_1": gid, "iso3": iso, "cropland_share": np.average(sub[m], weights=w[m]),
                         "n_cells": int(m.sum())})
        else:  # province smaller than one cell: value at its centroid
            p = g.geometry.iloc[i].representative_point()
            rows.append({"gid_1": gid, "iso3": iso,
                         "cropland_share": crop[int((90 - p.y) * 12), int((p.x + 180) * 12)], "n_cells": 0})
    print(iso, len(g), flush=True)

out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
print(out.cropland_share.describe())
