# Project: Do commodity price shocks increase deforestation?

EPFL master course project (MGT-499, Data Science & Causal Inference for Sustainability), group of 3
(Andrew Eberhardt, David Rodrigues Melo, Pelin Koç). Repository: `AndrewEberhardt/DataScienceProject`.

## How to work with me
- Go step by step: do one step of the task list below, show the result, then stop and wait for my go.
- Answer me in French. Code comments, notebook text and figure labels in English.
- Never use long dashes in any text.
- Every graph: title, axis labels, legend (when there is more than one series), data source under it.
- Course rule: AI-generated text must not be copy-pasted into the report. For notebook prose, explain
  what to write and let me write it.
- Do not change existing notebooks (`1-Forest-Loss.ipynb`, `2-Bivariate-Data.ipynb`, `Commodities.ipynb`,
  `david/*`) unless I ask. New work goes in a new notebook (see below).
- Before running anything long or downloading data, tell me what you will do.

## Data rules
- Country-level datasets are merged on `iso3` + `year`; grid-level datasets on `cell_id` + `year`.
- In notebooks, load data through raw GitHub URLs, never local paths, so the grader can run the notebook
  top to bottom:
  `BASE = "https://raw.githubusercontent.com/AndrewEberhardt/DataScienceProject/main/data/"`
- New raw files go in `data/raw/...`, derived files in `data/processed/...`. Log every new source in
  `docs/data_log.md` (source, URL, download date, variables, units). Files must stay under 100 MB.
- Heavy preprocessing that cannot run in a notebook (Hansen tiles, about 30 GB) lives in `scripts/`, is run
  once locally, and only its aggregated output is committed.
- Python packages are listed in `requirements.txt` (pandas, numpy, linearmodels, statsmodels, matplotlib,
  wbgapi, geopandas, rasterstats, rasterio, pyfixest).

## Sample (fixed, do not change)
62 countries with at least 30% of their territory between 30N and 30S (Natural Earth borders,
equal-area projection ESRI:54034) and at least 1 Mha of tree cover in 2000. Excluded: Algeria, Chile,
New Caledonia, South Sudan. Three regions: Latin America & Caribbean, Africa, Asia-Pacific
(from the Natural Earth continent field). List of countries: `data/processed/shock_panel.csv`.
Grid cells: every GAEZ 5 arc-minute cell of the 62 countries (GADM 4.1 borders) with forest in 2000.
A flag `in_tropics` marks cells within 23.44 N / S (the band of Berman et al.).

## Story of the project (for the article)
1. Midterm: three commodities (palm oil, soybeans, beef), country-level price shocks.
2. Beef set aside: world beef prices barely reach local markets (0 of 21 countries show a correlation
   above 0.5 between world and local prices, `david/david.com.price.ipynb`).
3. Country-level exposure designs for palm and soy (FAOSTAT area, then GAEZ suitability, then provinces)
   were tried and dropped: placebos and trend tests failed, national policies confound the result.
   The code is kept under the git tag `pre-cleanup` (notebooks 3 to 6).
4. Final design: replicate and extend Berman et al. (2023) at a finer resolution and over a longer period.
5. Beef tested directly (notebook 5): with world prices its effect cannot be identified (it is confounded
   with the trend of cattle areas), which is why the index keeps the 13 crops.
6. After the meeting with the professor (25.11.2026: interpret the results in numbers, think about
   controls, so causality): the Berman design fails a leads test (the index of t+2 predicts deforestation
   as well as the index of t), so its effect mixes prices with regional deforestation trends. Controls for
   characteristics of 2000 x year and province x year fixed effects divide it by about 3 (main model 0.37,
   lower bound 0.12 with cell trends). New message: crop prices do raise deforestation, about 16% of tree
   cover loss over 2001-2025 (45 Mha), against 36% with the Berman design.
   Since 02.12.2026 (permutation and sensitivity checks), the result is reported as a RANGE: beta 0.12 (cell
   trends) to 0.37 (main model), 5% to 16% of 2001-2025 loss due to prices. The sign is robust (permutation
   p = 0.004, positive with cell trends); the size is not (Cinelli-Hazlett, Oster).

## Research design: Berman et al. (2023), finer and longer

### Question
Do increases in world crop prices cause deforestation in the tropics, and does the answer of
Berman et al. (2023) hold at a finer resolution (9 km instead of 55 km) and after 2018 (until 2025)?

### Equation (shift-share reduced form, as in Berman et al. 2023, eq. 3)
```
asinh(Defor[c,t]) = beta * ln(Price[c,t]) + eta[c] + nu[country, t] + e[c,t]
```
- `c` grid cell, `t` year. `eta[c]` cell fixed effects, `nu[country,t]` country x year fixed effects
  (absorb national policies, macro shocks and the common price trend).
- `Defor[c,t]`: number of Hansen pixels lost in cell c in year t among pixels with tree cover in 2000
  above 25 percent (50 percent as robustness).
- Price index: `Price[c,t] = sum_i alpha[i,c] * P[i,t]`, with relative suitability
  `alpha[i,c] = S[i,c] / sum_j S[j,c]` (GAEZ v4 suitability index) and `P[i,t]` the real world price of
  crop i (World Bank Pink Sheet, base 100 in 2000). Contemporaneous price in the baseline,
  lags t-1 and t-2 as robustness.
- Estimation: `pyfixest.feols` (three-way fixed effects are not possible in `linearmodels`).
  PPML (`pyfixest.fepois`) on pixel counts: main results since 02.12.2026 (see Main model below).
- Standard errors: clustered at a level coarser than the 9 km cell (0.5 degree block or GADM province),
  because neighbouring cells are strongly correlated; Conley (500 and 1000 km) as robustness.
  Berman et al. cluster by 0.5 degree cell.

### Main model (since 25.11.2026, notebook 4 section 14, step 4 of the controls ladder)
```
asinh(Defor[c,t]) = beta * ln(Price[c,t]) + eta[c] + nu[province, t] + mu[forest decile, t]
                    + gamma_t * (share protected 2000, ln(1 + cattle 2000), average suitability)[c] + e[c,t]
```
- `nu[province,t]`: GADM 4.1 level-1 province x year (1,275 provinces), assigned in notebook 4
  (`assign_provinces`, cell center, else nearest province of the same country).
- Controls: only characteristics measured in 2000, interacted with year. Nothing measured after 2000
  (roads, population, farm area): prices may have changed it (bad controls).
- Lower bound: + a linear trend for each cell (`cell_id[t]` in pyfixest). The Berman design (cell +
  country x year only) is kept as the comparison.
- Framing (decided 02.12.2026): report a range, not one number.
- Estimation (decided 02.12.2026, after the professor's comment on asinh): MAIN RESULTS IN PPML (`fepois` on pixel
  counts, elasticity), asinh OLS kept for the replication of Berman et al. and for the checks that need a linear
  model (leads, permutation, Cinelli-Hazlett, Oster). No log-log: 31% of cell-years are zeros; ln(y + c) and asinh
  depend on c and units (Chen and Roth 2024, QJE). PPML main model on ALL cells = mean of 5 disjoint random
  groups of 20% (memory): 0.374 (SE 0.106, scaled x1.78 by the Berman-design ratio) = asinh 0.369 -> 16% of
  2001-2025 loss (46 Mha, CI 8-24%); lower end = cell trends in OLS, 5% (16 Mha). Article range: 5% to 16%,
  against 31% (PPML Berman design 0.81) to 36% (asinh): between a sixth and half.
- Sample: cells with a cattle density and a protected share (474,721 of 511,427).

### Variables and choices
- Cells: GAEZ v4 grid, 5 arc-minutes (about 9.2 km at the equator), 2160 x 4320, EPSG:4326.
  `cell_id = row * 4320 + col`. File: `data/processed/grid_cells.csv.gz` (one row per cell, wide in years).
- Deforestation: Hansen Global Forest Change v1.13, 2001-2025. Validated against GFW country tables.
- Crops (13): banana, cocoa, coconut, coffee, cotton, maize, oil palm, rice, soybean, sugarcane, tea,
  tobacco, wheat. Barley and sorghum (in Berman's 15) are dropped: the Pink Sheet stops them in 2020.
- Suitability: GAEZ v4, CRU TS 3.2 1961-1990, high input, rainfed, index 0-10000
  (`data/raw/gaez/sxHr_{crop}.tif`). Rice = max(dryland `rcd`, wetland `rcw`).
  Berman et al. use GAEZ v3 (percentage of maximum attainable yield): the closest v4 equivalent.
- Prices: `data/processed/commodity_prices_annual.csv` (`price_real`). Pink Sheet series:
  Banana US, Cocoa, Coconut oil, Coffee (Arabica and Robusta averaged), Cotton A Index, Maize, Palm oil,
  Rice Thai 5%, Soybeans, Sugar world, Tea avg 3 auctions, Tobacco US import u.v., Wheat US HRW.

### Steps of the results
1. Replication: 0.5 degree cells, 2001-2018, 15 crops (barley and sorghum exist until 2018), in the
   tropics band. Target: beta close to 1.27 (Berman et al., Figure 1, Model 1). Also compare our cell
   counts with their replication data (Zenodo 7044013).
2. Finer: 9 km cells, same period and crops.
3. Longer: 9 km cells, 2001-2025, 13 crops. Does the effect hold after 2018 (2021-2022 price spike)?
4. Heterogeneity as in Berman et al.: deciles of forest cover in 2000; distance to port, distance to
   capital, night lights in 2000 (if time allows).
5. Contribution of prices to deforestation: predicted deforestation with observed prices vs prices
   fixed at their 2001 level (Berman et al., footnote 10).
6. Robustness: canopy 50 percent, PPML, lags, average suitability x year FE, without large producers,
   Conley SE, regions separately.

### Beef (separate section, done in notebook 5)
Cell level: `asinh(Defor[c,t]) = beta ln Price[c,t] + gamma ln P_beef[t] x ln(1 + Cattle2000[c])`
+ average suitability x year + cell FE + country x year FE. Cattle density in 2000 from AGLW (Du et al.
2025), a map that is not shaped by our period (within-country correlation 0.19 with crop suitability).
Country level: DeDuCE "Cattle meat" deforestation on ln P_beef x export share (FAOSTAT trade, exports /
production of item 1806), and on local producer prices (FAOSTAT PP). Berman et al. only add meat to their
index in an appendix (1.27 -> 1.54 on their data; the two indices have a within correlation of 0.98), they
never estimate a beef effect on its own.
Tried and dropped: GAEZ Napier grass (`nap`) as pasture suitability (within-country correlation 0.83 with
crop suitability, gave an unstable negative sign); Berman's `meat` layer (undocumented, 0.88 correlated with
his `energy` layer).

## Task list (one step at a time, wait for my go between steps)
1. Done: clean the repository (tag `pre-cleanup`), branch `andrew-cleanup-berman`.
2. Done (18.11.2026): Hansen aggregation to 5 arc-minute cells. 121 tiles (5 ocean tiles do not exist,
   HTTP 404). `grid_cells.csv.gz`: 511,427 cells, 62 countries, 30 MB. Validation vs GFW (threshold 25):
   sample totals 1.002 (extent) and 1.001 (loss), every country within 3% except Suriname (loss 1.05,
   border cells with French Guiana). Raw tiles (29 GB) kept in `~/Data/hansen_gfc_v1.13/`.
3. Done (18.11.2026): `notebooks/3-Crop-Price-Index.ipynb` runs top to bottom (1.5 min). Within-country
   share of suitability variance 54-74% (Berman: 50-74%). SD of ln index after cell + country x year FE:
   0.047 (13 crops, 2001-2025), 0.038 (15 crops, 2001-2018). Output `grid_suitability.csv.gz` (11 MB).
   Done (19.11.2026): weight maps of the 13 crops (same colour scale, `crop_weight_maps.png`) and of the
   4 forest-risk crops for the article (cocoa, oil palm, soybean, coffee, `crop_weight_maps_article.png`).
4. Done (18.11.2026): `notebooks/4-Grid-Regressions.ipynb` runs top to bottom (9 min, peak 9.7 GB RAM).
   OLS asinh: replication 0.5 deg 2001-2018 beta 1.97 (Berman 1.27); 9 km 2001-2018 1.07;
   MAIN 9 km 2001-2025 0.96 (+0.31 after 2018); 0.5 deg 2001-2025 1.66. Significant with block, country
   and Conley SE. Permutation of prices across crops (1,000 draws, exact closed-form demeaning, balanced
   panel): p = 0.10 (replication), 0.06 (9 km 2001-2018), 0.03 (0.5 deg 2001-2025), 0.006 (MAIN).
   Possible thesis: Berman's design does not pass the permutation test on its own period and resolution;
   finer cells and the post-2018 shocks (cocoa, coffee) make the result credible.
   PPML elasticities: 0.5 deg 1.50 / 9 km 1.06 (2001-2018, 15 crops); 0.5 deg 1.07 / 9 km 0.84
   (2001-2025, 13 crops): about 30% smaller at 9 km. Robustness stable (canopy 50: 0.95, t-1: 0.69,
   t-2: 0.81, avg suitability x year: 1.19, tropics only: 1.07). Contribution of prices (share of predicted deforestation due to price changes, as Berman: "responsible
   for 35% of predicted forest loss"): MAIN 44%, replication 0.5 deg 2001-2018 56% (Berman 35%).
   (19.11.2026: contribution was (obs-cf)/cf = 77%, now (obs-cf)/obs. Decile model, contribution and avg suitability x year corrected; they were misaligned
   because pyfixest with copy_data=False resets the DataFrame index. Use `panel_pos()`, never `d.index`.)
   (a) Done (19.11.2026), section 9: 2001-2018 with 13 crops gives 2.07 (0.5 deg) and 1.12 (9 km), close
   to 15 crops (1.97 / 1.07): the crop set barely moves beta, the lower beta over 2001-2025 comes from the
   period. But permutation p drops to 0.022 (0.5 deg) and 0.004 (9 km) with 13 crops: the weak p of the
   replication comes from barley and sorghum, so the thesis above must be nuanced.
   (b) Done (19.11.2026), section 10: adding the price index of neighbouring land (rings 9-18, 18-30,
   30-55 km and a far ring 60-110 km) moves the effect to the neighbours (own cell 0.97 -> 0.16-0.18);
   the far ring absorbs everything (1.27-1.30), total 1.43. Not local spillovers: deforestation responds
   to the crop mix of the whole region (about 100 km). Neighbour indices explain 91% of the within
   variation of the own index.
   Protected areas Done (19.11.2026), section 11 (WDPA Nov 2026, `scripts/build_protected_areas.py`,
   `grid_protected.csv.gz`): interaction lnP x share protected before 2001. Raw +0.06 (ns); with forest
   deciles x lnP -0.30; strict (IUCN I-IV) -0.33, with deciles -0.63; share protected 2001-2025 +0.26 [Berman design; with the main model the sign flips, see task 7(g)]
   (new areas created where pressure was high: selection, not causal).
   (c) Done (19.11.2026), section 12, `scripts/compare_berman.py` -> `berman_comparison.csv`, `berman_prices.csv`.
   Berman replication data (Zenodo 7044013, in ~/Data/berman_replication/). His regression in Python on his data: 1.267 (0.088), exact. Matched
   0.5 deg cells: 11,856 common; deforestation identical (corr 1.00, totals 0.997), forest 2000 0.993.
   Our outcome + his index: 1.315; our outcome + our index: 2.19 on the same cells. The whole gap is the
   price index: (1) price series: his banana and sugar differ from ours (his sugar is not "Sugar, world";
   his banana alone moves 2.19 to 1.79, his sugar alone to 2.05); (2) GAEZ v3 vs v4 weights (rice 18% vs
   11%, corr of weights 0.7-0.9; our weights + his prices 1.69, his weights + our prices 2.11: prices matter
   more); (3) an undocumented step: his index rebuilt from his own files gives 1.75 (within corr 0.996 with
   his index), not 1.31 (his index on the common cells). Sign and significance hold in every variant (1.2 to 2.2).
   (d) Done (19.11.2026): switch RECOMPUTE (default False) in notebook 4. 9 km models are in `if RECOMPUTE:`
   blocks; their results are read from `data/processed/results/` (10 CSV, 76 KB). Default run: 75 s,
   about 3 GB RAM (0.5 deg models estimated live). RECOMPUTE = True: about 15 min, 10 GB, rewrites the CSV
   (identical numbers checked). Any change to a 9 km model needs a RECOMPUTE run and a commit of results/.
   NEXT: plan of the final article (task 6).
5. Done (20.11.2026): `notebooks/5-Beef-Exports.ipynb` runs top to bottom from GitHub (20 s, 1.8 GB RAM;
   RECOMPUTE = True: about 4 min, 10 GB, rewrites `results/beef_grid_9km.csv`). Inputs built once by
   `scripts/build_beef_data.py` from raw data outside the repo (AGLW `Cattl_2000.tif` extracted alone from the
   7.4 GB Zenodo archive with HTTP range requests, in `~/Data/aglw/`; FAOSTAT trade in `~/Data/faostat_tcl/`):
   `grid_cattle.csv.gz`, `beef_export_share.csv`. Export for the article: `results/beef_summary.csv`.
   Cell level (9 km, 2001-2025, SE by country): beef term -0.26 (0.06), the same with 3- and 5-year moving
   averages and 5-year periods; forest 2000 x year: -0.21; + cattle x linear trend: -0.03 (0.11); + trend and
   forest: -0.01; beef price without its trend: -0.03. By region: Latin America -0.35 without trend, +0.09
   (0.12) with regional trends. The negative sign is a trend: deforestation moved away from old cattle areas
   while the real beef price doubled (114 -> 244, 2000 = 100). The crop index stays at 0.94-1.23.
   Country level: export share x beef price on cattle deforestation, nothing in any version (SE 1.5 to 7);
   placebo on crop deforestation significant once (-10.1, p = 0.04): noise. Brazil is 68% of cattle
   deforestation (31.9 of 46.9 Mha) and only became an exporter after 2000 (share 2% in 1996-2000, 20% in
   2001-2023). Local producer prices: the 14 countries with 10+ years make 6% of cattle deforestation
   (Brazil 2001-2006 only), coefficient negative (reverse causality), not causal.
6. Final article notebook (Medium style, max 3,000 words, technical parts in an appendix).
   Skeleton done (19.11.2026): `notebooks/6-Article.ipynb`, 11 sections + appendix, all code reads small files
   (results/summary.csv, inference.csv, contribution.csv exported by notebook 4, beef_grid_9km.csv and
   beef_summary.csv exported by notebook 5); runs in about 1 min from GitHub. Every prose block is a
   "To write (Andrew)" placeholder with the points and numbers to cite. A word count cell checks the 3,000
   word limit. Section 9 (beef) done (20.11.2026): points to write, figure (beef term with and without the
   trend of cattle areas), Appendix A.5 (all beef estimates); AI tools and Reproducibility are now A.6 / A.7.
   Updated (25.11.2026): To write points of the hook and sections 4, 5, 10, 11 rewritten with the main model;
   code reads controls_9km.csv, identification_9km.csv and effect_size_9km.csv (ladder figure in section 4,
   share figure in section 5, full tables in A.3); contribution.csv (old 44%) is no longer used.
7. Done (25.11.2026), after the meeting with the professor, in notebook 4 (default run 84 s from GitHub):
   (a) Section 13, identification checks, `results/identification_9km.csv` (RECOMPUTE: about 4 min, 13 GB):
   province x year FE 0.38; leads of the index in the Berman design fail (t 1.04, t+1 -0.06, t+2 0.98);
   cell trends 0.13; first differences 0.22; leave one crop out 0.75 (banana) to 1.17 (cocoa). At 0.5 degree:
   cell trends 0.05 (ns), first differences 0.26. Figure `leave_one_crop_out.png`.
   (b) Section 14, controls ladder, `results/controls_9km.csv` (RECOMPUTE: about 30 min, more than 10 GB):
   1. cell + country x year 0.99; 2. + forest 2000 deciles x year 0.64; 3. + protected, cattle, average
   suitability (2000) x year 0.72; 4. province x year (MAIN) 0.37; 5. + cell trends 0.12. Detrended index
   (each crop price divided by its log-linear trend 2001-2025): 0.26, 0.27, 0.25, 0.15, 0.14, but unstable
   across periods (0.57 for 2001-2018, 0.06 for 2001-2023) and its t+1 lead is significant: a check only.
   Figures `controls_ladder.png`, `detrended_prices.png`.
   (c) Section 15, size of the effect, `results/effect_size_9km.csv`: sample loss 285.9 Mha (11.4 Mha per
   year). Main model: typical shock (SD of ln index after cell + province x year FE, 0.032) +1.2%; all prices
   +10% = +0.40 Mha per year; share of 2001-2025 loss due to prices 16% (45 Mha, CI 13-19%), Berman design 36%
   (104 Mha), lower bound 5%; 2024 cocoa spike (+121% real) +3.2% (0.73 Mha). Formula: loss x
   exp(-beta (lnP - lnP 2001)) with observed loss (not the decile model of section 6). GAEZ spreads cocoa over
   all humid forests (median weight 7%, max 21%), so no cocoa map by country. Figure `share_due_to_prices.png`.
   (d) Done (02.12.2026), section 14, permutation test of the MAIN model (section 7 only tested the Berman
   design, p = 0.006): price series shuffled across the 13 crops, 1,000 draws, same cells, outcome, controls
   and fixed effects. True beta 0.3693, p = 0.004, 95th percentile of |beta| under permutation 0.25. Computed
   by `scripts/permutation_main_model.py` (run from the repo root, about 15 min, 10 GB): FE and the 72 controls
   partialled out once (Frisch-Waugh-Lovell), each draw only demeans the new index. Result
   `results/permutation_main_9km.csv` (first row true beta), figure `permutation_main.png`. Options for further
   checks: `docs/robustness_main_result.pdf` (2 pages: permutation, Cinelli-Hazlett, Oster, range; DML not done).
   (e) Done (02.12.2026), section 16, sensitivity to unobserved confounders, `scripts/sensitivity_main_model.py`
   (about 2 min, 10 GB; data built by `scripts/main_model_data.py`, shared with the permutation script),
   `results/sensitivity_9km.csv`. Computed from residual sums of squares after FWL; reproduces ladder steps 1,
   3 and 4 exactly. Cinelli-Hazlett: robustness value 0.84% (beta = 0), 0.25% (not significant, clustered SE).
   A confounder as strong as forest deciles x year would bring beta to -0.35 (k for beta = 0: 0.5); as strong
   as average suitability x year: 0.16 (k = 1.7); protected and cattle need k > 20. Province x year explains
   45% of the index (bounds meaningless, not reported). Oster (Berman design -> main model, R2 net of cell FE
   0.066 -> 0.155): delta 1.13 and beta* 0.04 with R_max = 1.3 R2; delta 0.34 with 2 R2; with total R2
   (0.76, R_max capped at 1) delta 0.06. Reading: sign robust, size depends on no confounder as strong as the
   dynamics of deforestation fronts, so the result is the range 0.12 (cell trends) to 0.37.
   Shared doc for the professor (Claude Docs, English): https://claude.ai/artifact/QAi9Ak2BU776rzYqUDRjFw.
   (f) Done (02.12.2026): notebook 6 rewritten around the range 0.12-0.37 (hook, sections 4, 5, 10, 11, A.2,
   A.4; sensitivity table in section 4, range band on the share figure, permutation histogram of the main
   model). Shared doc for the professor updated (lead, Table 2 permutation row, new Table 3 sensitivity,
   size table, question 1). DML decided against (02.12.2026): it only checks the functional form of observed
   controls, while the result is fragile to unobserved ones.
   (g) Done (02.12.2026), protected areas rerun with the main model, `scripts/protected_main_model.py` (about
   20 min, 12 GB; `... 6` reruns only spec 6), `results/protected_areas_main.csv`, notebook 4 end of section 11,
   figure `protected_areas_main.png` (both designs). The interaction CHANGES SIGN: share protected x lnP +0.96
   (Berman design +0.06 ns), with forest deciles x lnP +0.92 (Berman -0.30); strict alone -0.49 (Berman -0.33),
   but with strict and other protection together both positive (strict +0.55, other +1.19, main effect 0.27);
   selection check -0.24 (Berman +0.26). USER DECIDED: no conclusion on protected areas; section 8 removed
   from notebook 6 (beef, limits, conclusion renumbered 8, 9, 10), one sentence in the limits; shared doc
   updated (Other results, question 4). Results of both designs kept in notebook 4.
   (h) Done (02.12.2026): neighbours (spatial scale) dropped from the article like protected areas. With the
   main model (26.11.2026, scratch run): own cell 0.26, far ring 60-110 km 0.37 but SE 0.33 by country (ns),
   and the far ring may bring back regional trends. Notebook 6 section 7 removed (now 7 beef, 8 limits,
   9 conclusion); hook, literature review, limit (5), extensions and conclusion no longer claim a regional
   scale. Notebook 4 section 10 kept with a note. Shared doc updated (Other results, comparison table).
   (i) Done (02.12.2026), PPML as main estimation, notebook 4 section 17 (Summary is now 18),
   `scripts/ppml_main_model.py` (20% random sample of cells, seed 0: the full sample needs more than 40 GB and
   swaps for hours; `python scripts/ppml_main_model.py 0.2 0 2,3` reruns chosen steps), `results/ppml_ladder_9km.csv`:
   step 1 0.84 (0.09) [all cells 0.81 (0.07)], 2 0.42, 3 0.64, 4 MAIN 0.30 (0.14, p 0.03); cell trends (step 5)
   do not converge (> 1 h), block trends (5b) stopped after 30 min. `scripts/ppml_effect_size.py` ->
   `results/effect_size_ppml_9km.csv` (same formulas as section 15, reproduces the asinh numbers exactly): main
   13% (38 Mha, CI 1-24%), typical shock 1.0%, +10% prices 0.33 Mha/yr, cocoa 2024 +2.6% (0.60 Mha); Berman
   design 32%. PPML permutation dropped (about 4 min per draw). Notebook 6 rewritten (hook, section 4 with the
   PPML ladder table, section 5, limits, conclusion, A.2); shared doc Table 4 + question 5; PDF section 5.
   (j) Done (02.12.2026), PPML on all cells: `python scripts/ppml_main_model.py folds 1,4` (5 disjoint groups,
   seeds 100-104 in ppml_ladder_9km.csv, about 25 min); groups 0.24/0.43/0.41/0.39/0.40, mean 0.374; step 1 mean
   0.814 vs 0.813 all cells at once (validates the averaging). `scripts/ppml_effect_size.py` writes
   `results/ppml_main_9km.csv` (mean, scaled SE) and uses it: main 16% (46 Mha), shock 1.2%, +10% prices
   0.41 Mha/yr, cocoa 2024 +3.2% (0.73 Mha); Berman design 31%. Notebooks 4 (section 17) and 6, shared doc, PDF
   updated; methods explainer doc (French) https://claude.ai/artifact/DFcqbaFwbjHxRmEqnixEPi.
   (k) Done (02.12.2026), professor's requests, notebook 4 section 18 (Summary now 19), `scripts/dml_main_model.py`
   (all cells, 15 min, sklearn HistGradientBoosting; lightgbm not installed):
   standardized effect = beta x SD of ln index after FE and controls (0.031): +1.1% per SD in the main model
   (asinh and PPML), raw SD 0.22 would give 8.1% (not used) -> `results/standardized_9km.csv`.
   DML (partially linear, within-group, 5 folds of 0.5 degree blocks, FE removed from predictions too, SE by
   block) -> `results/dml_9km.csv`, `figures/dml.png`: L check (linear, out of fold) 0.35; A trees on controls
   0.28 (0.04); B forest only through trees 0.36; C + lat/lon 0.24. All inside 0.12-0.37: 0.37 = upper end.
   Shared doc Table 5 + question; PDF section 6; notebook 6 (section 4 point 7 + DML table, section 5, limits).
   (l) Done (02.12.2026), why not log(y + c): `scripts/log_constant_main_model.py` (main model, all cells, 16 min)
   -> `results/log_constant_9km.csv`, `figures/log_constant.png`, notebook 4 end of section 17, notebook 6
   table in section 4, shared doc (after Table 4), PDF section 5. beta: log(y+1) ha 0.20, asinh ha 0.23,
   log(y+1) px 0.33, asinh px 0.37, log(y+0.01) px 0.64, asinh m2 0.82, log(y+0.0001) px 0.96 (professor's
   suggestion), log(y) zeros dropped 0.16; PPML 0.37 whatever the unit.
   (m) Done (02.12.2026), LEADS TEST OF THE MAIN MODEL FAILS: `scripts/leads_shape_main_model.py`,
   `scripts/leads_diagnostic.py`, `scripts/permutation_leads.py` (1,000 draws + `loo`). Index t+2 0.43 vs t 0.44
   (2001-2023; cell trends 0.19 vs 0.17); t-2..t+2 together 0.58, -0.16, 0.51, 0.01, 0.49; permutation p t 0.011,
   t+2 0.003; residual corr(t, t+2) -0.09; no single crop drives it. FRAMING (applied in notebook 6, shared doc,
   methods doc, PDF): association robust to controls and permutation, NOT an established causal effect; 5-16% are
   upper bounds. Shape: close to linear (square -0.38, t -2.3; rises 0.32, falls 0.42). Notebook 4 section 19.
   (n) Done (02.12.2026), heterogeneity: `scripts/heterogeneity_main_model.py` (asinh, effect + leads per group),
   `scripts/ppml_heterogeneity.py` (PPML by forest cover, 5 groups). Region: LatAm 0.42, Asia-Pac 0.38, Africa
   0.23. Forest low/mid/high: asinh 0.21/0.41/0.53, PPML 0.87/0.49/0.22 -> reverses, NOT interpreted. Period:
   effect 0.38/0.36; lead t+2 0.16 in 2001-2012 vs 0.59 in 2013-2025 (hypothesis: Hansen detection change ~2011-13).
   Rule written everywhere: PPML for the reported numbers, asinh for checks that need a linear model or many fits.
   Analyses are FINISHED; no new runs unless the user asks.
   OPTIONAL, only if time (user decision 02.12.2026, in this order): (1) leads test on Berman et al.'s own
   replication files (0.5 degree, 2001-2018, ~10 min): if the t+2 lead shows up there too, the problem is in the
   published design, not in our data choices; (2) Rotemberg weights (Goldsmith-Pinkham et al. 2020): which crops
   carry the identification; (3) test the Hansen detection-change hypothesis (lead small before 2013); (4) another
   design (IV, other prices): out of scope before December 18.
   NEXT: the user writes the article text (notebook 6, 109 of 3,000 words on 02.12.2026); before submission,
   merge into main and switch BRANCH in notebooks 3 to 6 (task 8).
   Done (07.12.2026): notebook 6 A.7 rewritten as a table (every file the article reads -> notebook or script, run
   time), missing references added (Chen-Roth, Chernozhukov et al., Cinelli-Hazlett, Clarke-Polselli, Oster);
   `scripts/build_prices.py` rebuilds `commodity_prices_annual.csv` from the Pink Sheet xlsx (byte-identical);
   Pink Sheet row of `docs/data_log.md` completed.
   Done (07.12.2026): only the .ipynb is submitted (no GitHub link). Notebook 6 now has an install cell (pyfixest,
   rasterio if missing), a word count that skips when the file is not found, and A.8: the 12 scripts of the 9 km
   models copied verbatim in cells `%%model_script <name> <args>` (RECOMPUTE = False by default; True downloads
   the inputs to notebooks/recompute/, runs each script there and compares with GitHub). If a script in scripts/
   changes, its cell in A.8 must be updated too. [Replaced 07.12.2026: A.8 is now generated by
   `python scripts/build_appendix.py` (all code of notebooks 3-5 and scripts/ in collapsible <details> blocks, which
   also fold in PyCharm; one RECOMPUTE cell downloads them from GitHub and reruns them). After ANY change to
   notebooks 3-5 or scripts/: rerun it (`--check` tells if A.8 is out of date).] RECOMPUTE = True path not yet tested end to end.
   Done (07.12.2026): RECOMPUTE = True tested end to end on `sensitivity_main_model` (copy of notebook 6 with the
   setup cells, fresh folder): inputs and GADM downloaded, provinces assigned, script run in 3 min, sensitivity_9km.csv
   identical to GitHub (max difference 0). fetch() now writes to a .part file and renames it. Still open: code of the notebook 4/5 results (summary, inference,
   controls_9km, identification_9km, effect_size_9km, beef files) is not in notebook 6; A.6 must mention that
   Claude wrote the A.7 table and the A.8 intro (or the user rewrites them).
8. Done (07.12.2026): `BRANCH = "main"` in notebooks 3, 4, 5 and 6, branch merged into `main` locally (push `main`
   with GitHub Desktop, then check that notebook 6 runs from GitHub). Later changes: commit on `main` or merge again.

Pushing: git in the Claude Code terminal has no GitHub credentials. Commit there, push with GitHub Desktop.

## Key references
- Berman, Couttenier, Leblois, Soubeyran (2023), "Crop prices and deforestation in the tropics", JEEM 119
  (working paper: FAERE WP 2022.08; replication files: Zenodo 7044013). The reference design.
- Hansen et al. (2013), "High-resolution global maps of 21st-century forest cover change", Science 342(6160).
- FAO and IIASA (2021), Global Agro-Ecological Zones v4 (GAEZ v4).
- Goldsmith-Pinkham, Sorkin and Swift (2020), AER: shift-share identification from the shares.
- Harding et al. (2021): commodity prices and deforestation in Brazil (cited by Berman et al.).
- Singh and Persson (2026), DeDuCE: deforestation attributed to commodities (beef section).
- Du et al. (2025), "Annual global grided livestock mapping from 1961 to 2021", ESSD 17, 5543-5556 (AGLW,
  Zenodo 17128483): cattle density in 2000 (beef section).
- Assuncao, Gandour and Rocha (2015), Environment and Development Economics: in the Amazon, crop prices
  raise deforestation but the effect of cattle prices is mixed (supports our beef result).

## Deadline
Final deliverable: December 18 at 16:00 (MGT-499 guidelines, docs/MGT-499_Project-guidelines.docx.pdf). Medium-style notebook article, max 3,000 words, technical
parts in an appendix. The notebook must run top to bottom from GitHub data.
