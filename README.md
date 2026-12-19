# Road Accidents in India: open data and dashboard

Machine-readable data extracted from the Ministry of Road Transport & Highways (MoRTH) annual report
**"Road Accidents in India"**, plus derived indicators for comparing States/UTs fairly. An interactive
dashboard (`index.html`, served by GitHub Pages) reads one file, `data/dashboard/dashboard_data.json`.

> Status: **pilot, 2024 edition only.** Earlier editions will be added and consolidated next.

## What's here

```
data/
  reference/     states.csv, state_aliases.csv, cities.csv
  processed/     clean CSVs, the files to use (see docs/data_dictionary.md)
  validation/    extraction checks and logged repairs
  raw/           put source PDFs here (not committed)
scripts/         extraction -> repair -> validation -> processed tables -> indicators
docs/            data_dictionary.md, indicator_plan.md
```

Key files:

* `data/processed/facts_long.csv`: every value from Annexures 2-50 (41k values; State/UT and
  50 million-plus cities, with all breakdowns).
* `data/processed/state_indicators_2024.csv`: about 95 indicators per State/UT. These include rates
  per lakh population, per 10k vehicles and per 1,000 km; KSI; risk factors; and road-user and
  road-type mix.
* `data/processed/reporting_quality_2024.csv`: under-reporting diagnostics and a 0-100 Reporting
  Completeness Score.
* `data/processed/national_timeseries.csv`: India 1970-2024.

## Dashboard

Open `index.html` through a web server (for example `python3 -m http.server`, then visit
http://localhost:8000). On GitHub: Settings -> Pages -> Deploy from a branch -> `main` / `(root)`.
The site then appears at `https://<your-username>.github.io/road-accidents-india/`.
Rebuild its data file with `python3 scripts/build_dashboard_data.py`.

## Data quality

* **All 957 count columns** in the State/UT and city annexures add up exactly to the printed
  All-India totals.
* NH + SH + other roads equals all roads for every state, year and metric (592 checks).
* 16 national figures cross-checked against the report's summary tables match exactly.
* 24 cells (in 13 small States/UTs) in Annexure 30 are misprinted in the PDF (two cells run together). They were repaired
  using the row and column totals; see `data/validation/repairs_2024.csv`.

## Reproduce

```bash
pip install -r requirements.txt     # plus poppler-utils for pdftotext
./run_pipeline.sh data/raw/road_accidents_in_india_2024.pdf 2024
```

## Licence

* Code (`scripts/`, `index.html`, `assets/`): MIT, see `LICENSE`.
* Derived data and documentation (`data/`, `docs/`): CC BY 4.0, see `LICENSE-DATA.md`.
  Please credit MoRTH as the original source.

## Caveats

Police-recorded data (FIR-based). Under-reporting of non-fatal crashes varies widely by state;
see `docs/indicator_plan.md` §3. Classification of grievous vs minor injuries also differs by
state (§2). Source: MoRTH, Transport Research Wing; reproduced for research and public information.
