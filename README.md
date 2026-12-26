# Places and People: Measuring Spatial Inequality in Iran with Nighttime Lights (1992–2024)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Stata](https://img.shields.io/badge/Stata-17-1A5F91)
![Data: DMSP + VIIRS + GHSL](https://img.shields.io/badge/Data-DMSP%20%2B%20VIIRS%20%2B%20GHSL-0B3D91)
![Status](https://img.shields.io/badge/Status-Writing%20Sample%20%26%20Pipeline%20Complete-success)

**M.Sc. Thesis in Economics, Graduate School of Management and Economics (GSME), Sharif University of Technology**<br>
**Author:** Armin Khalilzadeh · **Supervisor:** Dr. Saeed Tajrishy

This repository contains the end-to-end replication pipeline (Python + Stata 17), publication figures, LaTeX tables, and documentation for measuring spatial inequality in Iran at two geographic scales—**30/31 provinces (1992–2024)** and **1,649 satellite-defined cities (2012–2024)**—and evaluating their descriptive co-movement with national household expenditure inequality (SCI HIES Gini).

> *Calendar convention:* Iranian statistical agencies report annual accounts on the Solar Hijri (SH) calendar (March 21–March 20). Throughout the documentation and papers, each SH year $y$ is labeled by its main Gregorian year $y + 621$ (e.g., 1371 SH = 1992/93 is written `1992`, and constant-price accounts in base year 1400 SH = 2021/22 are referred to as constant 2021 prices).

---

## 📄 Document

- **[PhD Writing Sample (PDF, 11 pp., Dec 2026)](docs/Khalilzadeh_PhD_Writing_Sample_Places_and_People.pdf)** — *Places and People: Measuring Spatial Inequality in Iran with Nighttime Lights, 1992–2024.* Standalone paper built from the full December 2026 pipeline.  
  *(Historical materials from the November 2026 M.Sc. proposal-defense stage are archived in [`docs/archive/`](docs/archive/).)*

<p align="center">
  <img src="output/figures/Map1_VIIRS_NTL_and_FlareMask_Zoom.png" width="92%" alt="Iran VIIRS Nighttime Lights, Gas Flares, and Pixel-Level Urban-Protected Masking">
</p>

---

## Overview & Key Empirical Findings

Answering whether spatial inequality in Iran moves together with interpersonal inequality from official statistics alone is constrained by short constant-price provincial accounts (2011–2023), historical border splits (28 → 30 → 31 provinces), and severe natural gas flaring—Iran ranks second globally behind Russia in flaring volume (World Bank, 2025)—which causes unmasked satellite imagery to mistake oil-field flares for booming cities.

This pipeline resolves these constraints and documents three core findings (all relationships interpreted strictly as descriptive measurement and co-movement):

1. **Physical preprocessing is decisive in a hydrocarbon economy.**
   - Linking calibrated DMSP (1992–2013, `DN > 7`) to native 500 m VIIRS (2012–2024) on the clean **2013** official overlap (`r = 0.962` in logs)—while discarding provisional 2012 and saturated simulated-DMSP layers—tracks **32 years of official national Non-Mining Real GDP (1992–2023)** closely in levels (β̂ = `0.801***`, R² = `0.949`), after linear detrending (β̂ = `0.588***`, p < 0.001), and across the pre-2004 backcasting decade (R² = `0.929`). Annual first differences are weakly related (`R² ≈ 0.02–0.13`), so the linked series tracks long-run levels rather than year-to-year growth.
   - Zeroing out non-urban pixels within 10 km circular buffers around **545 World Bank GFMR / VIIRS Nightfire flare sites** while protecting built-up settlements via `GHS-SMOD 2020 >= 21` removes **92 net uninhabited flare pseudo-cities** (`1,741 → 1,649` clusters at baseline `Fixed 2018, T=5`) and strips **0.21–0.26 Gini points** of artificial upward bias from inter-city inequality (and **0.20–0.23 Gini points** from 31-province light-per-capita inequality).

2. **Provincial GDP declined modestly while flare-masked light inequality rose at both scales over 2013–2024.**
   - **Provincial Non-Oil GDP inequality (30 stable units):** peaked at `0.2485` in 2008, stepped down to `0.2235` in 2013, stood around `0.227–0.232` through 2022, and dropped to `0.2131` in 2023; on 31 modern provinces (`2013–2024`), the chain series moved from `0.2367` to `0.2226`.
   - **Inter-city light-per-capita inequality (`1,554` inhabited cities, 10 km flare mask):** rose from `0.3989` in 2013 to `0.4564` in 2022 before easing to `0.4269` in 2024 (net `+0.0281`), replicated across `MLD` (`0.367 → 0.415`), `Theil T` (`0.410 → 0.561`), dynamic borders, and `T = 3` (`2,168` cities).
   - **Like-for-like 31-province light-per-capita inequality (10 km flare mask):** follows virtually the same path—rising from `0.2204` in 2013 to `0.2663` in 2022 and easing to `0.2496` in 2024 (net `+0.0292`, `r = 0.870` with cities)—showing that the divergence from provincial GDP reflects the data source (lights vs. accounts) rather than city vs. province aggregation alone.

3. **Co-movement with national interpersonal inequality (HIES Gini).**
   - Over three decades (`1992–2024`), provincial GDP inequality correlates positively with SCI's national household expenditure Gini in levels (`r = 0.49–0.66`), reflecting a shared downward secular shift; linear detrending (`p ≥ 0.119`) and first differences (`r_Δ ≈ −0.04 to −0.16`) yield null associations.
   - Over `2013–2024` (`T = 12`), flare-masked light inequality co-moves positively with HIES Gini at **both** the city level (`r_lvl = 0.644–0.682`, `r_det = 0.485–0.550`, `p_det = 0.044–0.077`) and—more strongly—the 31-province level (`r_lvl = 0.817`, `p = 0.001`; `r_det = 0.763`, `p = 0.005`), whereas provincial GDP inequality is insignificant. In a like-for-like standardized horse race (`Urban NTL` vs. `Prov31 NTL`), provincial light inequality absorbs the joint signal (`+1.055**`, `p = 0.024` vs. `-0.273`, `p = 0.557`), while unmasked lights collapse to noise (`p = 0.338`). With twelve annual observations, all associations are strictly descriptive.

### Summary Table of Main Results

| Validation / Empirical Test | Sample / Geography | Headline Result |
|---|---|---|
| National macro check: Log Non-Mining Real GDP on 10 km NTL | `1992–2023` (N = 32) | β̂ = `0.801***` (HAC SE `0.036`), R² = `0.949`; detrended β̂ = `0.588***` (p < 0.001) |
| Pre-2004 backcasting decade macro check | `1992–2003` (n = 12) | β̂ = `0.638***`, R² = `0.929` |
| Provincial calibration: Total-Level FE (`Dataset A`, Non-Oil) | 30 units, `2004–2022` (N = 570) | β̂ = `0.266**` (Cluster SE `0.103`), within-R² = `0.601` |
| 2023 holdout forecast vs. naive benchmarks (Non-Oil) | 31 provinces, `2023` | Pure VIIRS level `0.1238` (FE+trend only `0.1222`); Chain-linked NTL `0.0715` (Combined `0.0654`) vs. Random Walk `0.0936` & Ex-Post Nat. Growth `0.0709` |
| Pre-split 28-unit historical check | 28 units, `2000–2003` (N = 112) | Chain-Linked `LogRMSE = 0.1175` (r = `0.9954`); Lessmann Eq. (1) 2000 Gini `0.2257` vs. actual `0.2266` |
| Satellite cities (`Fixed 2018, T=5`, 10 km urban-protected mask) | `1,554` inhabited cities, `2013–2024` | Pop-weighted Gini `0.3989` (2013) → `0.4564` (2022) → `0.4269` (2024), Δ = `+0.0281` |
| Like-for-like 31-province pure VIIRS light per capita (10 km mask) | 31 provinces, `2013–2024` | Pop-weighted Gini `0.2204` (2013) → `0.2663` (2022) → `0.2496` (2024), Δ = `+0.0292` (`r = 0.870` with cities) |
| Co-movement with HIES Gini (Newey–West HAC) | `2013–2024` (T = 12) | Urban 10 km: `r_lvl = 0.644–0.682`, `r_det = 0.485–0.550`; Prov31 NTL: `r_lvl = 0.817`, `r_det = 0.763***`; Unmasked: `r = 0.385` (n.s.) |

<p align="center">
  <img src="output/figures/Fig0_National_Macro_Validation_1371_1402.png" width="49%" alt="32-Year National Macro Validation">
  <img src="output/figures/Fig3_Backcast_1371_1403_Horizons_and_1379_Validation.png" width="49%" alt="33-Year Provincial Backcast Envelope and Validation">
</p>
<p align="center">
  <img src="output/figures/Fig1_Urban_GE_Alpha_and_Definitions_2012_2024.png" width="49%" alt="Urban Satellite-City Inequality Across Definitions and Masks">
  <img src="output/figures/Fig5_Selected_Trends_vs_HIES_Individual_Gini.png" width="49%" alt="Spatial Inequality vs. National HIES Gini">
</p>

---

## Methodology & Data Architecture

1. **Boundary Harmonization (30 / 31 / 28 Tracks):**
   - **30 stable units (`1992–2024`):** Merges Tehran and Alborz (`Tehran_Alborz`) to maintain exact boundary consistency across Alborz's 2010 separation.
   - **31 modern provinces (`2011–2024`):** Keeps Tehran and Alborz separate over the official-accounts and VIIRS era without fabricating pre-2011 Alborz accounts.
   - **28 pre-split units (`2000–2003`):** Aggregates Greater Khorasan (`Unified_Khorasan`) solely to validate 2004–2022 model backcasts against historical 2000–2003 SCI regional accounts.
2. **Provincial GDP Deflation & Splicing (`2004–2023`):**
   - Nominal six-sector and Non-Oil GDP accounts (`2004–2014`) are deflated via national sectoral implicit deflators (backcast using CPI + 2012–2014 sectoral inflation wedges) and backward-spliced onto SCI constant-2021 accounts (`2011–2023`) using 4-year geometric-mean overlap ratios.
3. **Reconstruction (`Dataset A` & `Dataset B`):**
   - **Dataset A:** Total-level province FE with a linear time trend γ(t − t₀) (Duan smearing retransformation), paired with Lessmann & Seidel (2017) Eq. (1) CRS per-capita productivity FE (`ln(GDP/Pop)` on `ln(NTL/Area)`) as a demographic-scaling backcast envelope, plus seamless chain-linked growth extensions.
   - **Dataset B:** Error-variance-weighted geometric composite of observed GDP and NTL-predicted GDP (`w = σ²_NTL / (σ²_GDP + σ²_NTL) = 0.788`, following Chen & Nordhaus 2011 and Henderson et al. 2012).
4. **Satellite-Defined Cities (`2012–2024`):**
   - Delineated directly on flare-masked 500 m VIIRS equal-area rasters (`EPSG:6933`) via radiance thresholding (`T ∈ {5, 3} nW/cm²/sr`), `3 × 3` cross morphological opening, 4-neighbor connectivity, and `≥ 8` pixels (`2.0 km²`), joined with mass-conserving interpolated `GHS-POP` (`99.91%` conserved).
5. **Inequality & Co-Movement Suite:**
   - Population-weighted Gini and Generalized Entropy `GE(α)` for `α ∈ {−1, 0, 0.5, 1, 2}` on positive per-capita levels; Newey–West HAC regressions in levels, linearly detrended levels, first differences, and standardized horse races against SCI's official HIES Gini.

---

## Repository Structure

```text
.
├── docs/
│   ├── Khalilzadeh_PhD_Writing_Sample_Places_and_People.pdf   # Primary Dec 2026 writing sample (11 pp.)
│   └── archive/                                               # Archived Nov 2026 proposal-defense materials
├── data/
│   ├── README.md                                              # Raw input inventory & provenance
│   └── shapefile/                                             # Iran 31-province ESRI shapefile
├── src/
│   ├── 01_data_pipeline/                                      # Raw raster masking, master panels, national & urban builders
│   └── 02_econometrics_and_figures/                           # 30/31-prov models, GE(alpha) audit, figures & LaTeX tables
├── stata/
│   ├── 04a_stata_provincial_calibration.do                    # Stata 17 FE + cluster SE calibration & OOS validation
│   ├── 04b_stata_hies_comovement_regressions.do               # Stata 17 Newey-West HAC co-movement & horse-race
│   └── run_national_regressions.do                            # Stata 17 32-year national macro validation
└── output/
    ├── figures/                                               # 10 publication PNGs (Fig0–Fig6, Map1–Map3)
    ├── tables/                                                # 5 LaTeX tables, Stata 17 regression CSVs & logs
    └── results/                                               # Aggregate inequality indices & validation summaries (CSV)
```

---

## Reproducing the Pipeline

```bash
pip install -r requirements.txt
```

1. **Raw data setup:** Place the raw satellite GeoTIFFs, World Bank flare CSVs, GHSL layers, and SCI Excel files according to [`data/README.md`](data/README.md).
2. **Upstream data builders (`src/01_data_pipeline/`):**
   - `build_provincial_ntl_harmonized.py` — Extracts provincial `calDMSP`, native 500 m `VIIRS`, and pixel-level flare masks.
   - `build_master_panel.py` — Deflates/splices provincial GDP (`2004–2023`) and builds the 30-unit and 31-unit master panels.
   - `build_national_panel.py` — Cleans SCI Annual National Accounts (`1961–2023`, base 2021) and builds the 32-year national macro series.
   - `build_urban_flare_masked.py` — Applies pixel-level flare masking to all 13 VIIRS rasters, delineates urban clusters (`Fixed 2018` & `Dynamic`, $T \in \{5,3\}$), and joins `GHS-POP`.
3. **Econometric models, inequality audit & figures (`src/02_econometrics_and_figures/` & `stata/`):**
   - Run `01_extract_ntl_30_and_31.py` → `02_build_provincial_panels_and_models.py` → `03_compute_all_inequality_trends_and_evaluate.py`.
   - Execute `stata/04a_stata_provincial_calibration.do`, `stata/04b_stata_hies_comovement_regressions.do`, and `stata/run_national_regressions.do` in Stata 17.
   - Run `04c_generate_figures_and_master_workbook.py`, `generate_national_figure.py`, and `05_build_latex_tables_for_papers.py` to regenerate all figures and `.tex` tables.

*Note on portability:* Scripts accept the workspace root via the `THESIS_ROOT` environment variable (defaulting to the local project structure) so paths can be pointed to any local data directory without editing code.

---

## Citation

If you use this code or derived outputs, please cite using [`CITATION.cff`](CITATION.cff) (or GitHub's **Cite this repository** button).

## Contact

**Armin Khalilzadeh**, M.Sc. Candidate in Economics, Sharif University of Technology<br>
Research interests: spatial and regional economics · applied microeconometrics · political economy<br>
✉️ arminkhalilzadeh@gmail.com · [LinkedIn](https://linkedin.com/in/armin-khalilzadeh)
