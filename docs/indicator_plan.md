# Indicator plan

This file sets out how the dashboard should compare States/UTs fairly. It covers what each
indicator means and what it can and cannot tell us. All formulas are implemented in
`scripts/derive_indicators.py`, and every column is defined in `data/processed/indicator_dictionary.csv`.

---

## 1. Fair comparison: normalising raw counts

Most annexures give absolute numbers, and ranking on those mostly ranks states by size. The
report prints rates only in Annexures 2–4, but those rates let us **back out each state's
denominators exactly**:

| Denominator | Years | How it is derived | Check against the national figure |
|---|---|---|---|
| Population | 2021–2024 | N ÷ (rate per lakh) × 10⁵, using the accidents, killed and injured rates combined with inverse-variance weights | Sum of states is within 0.03% of the Annexure 1 national figure |
| Registered vehicles | 2022 | N ÷ (rate per 10k vehicles) × 10⁴ | Within 0.01% |
| Road length (excludes JRY roads) | 2022 | N ÷ (rate per 10k km) × 10⁴ | Annexure 1 includes JRY roads, so its total is higher |

The rates are printed to one decimal place, so each estimate carries a small rounding error. We
store the error bound (`rel_error_max`). It is under 1% for every state except vehicles in
Lakshadweep (3%) and Chandigarh (1.8%).

With these denominators, any count in any annexure can be expressed:

* **per lakh (100,000) population.** This is a public-health burden measure and the default for ranking.
* **per 10,000 vehicles.** This is a risk-per-unit-of-traffic proxy. *Caveats:* the vehicle stock
  is from 2022, and vehicles are counted where they are registered, which is not where they are
  driven. Delhi, Chandigarh and Puducherry look artificially safe on this measure.
* **per 1,000 km of road.** This shows network density. *Caveat:* the length is dominated by rural
  roads, so dense urban UTs score very high.

**Still missing:** state-wise National Highway length, which would allow "NH deaths per 100 km".
It can be added from MoRTH's *Basic Road Statistics* when you want it.
Vehicle-kilometres travelled, the ideal exposure measure, is not published anywhere for Indian states.

## 2. Fatal and serious injuries ("KSI")

Grievous and minor injuries are reported separately in almost every 2024 annexure (8, 13, 18,
20–27, 35, 37–39, 41, 45–50). We therefore compute **KSI = killed + grievously injured** for
states, cities and every category (cause, vehicle, road feature, weather, month and so on). The
results are in `ksi_by_dimension_2024.csv`.

**Important finding:** states classify injuries as grievous very inconsistently. The grievous
share of all injuries runs from 4.5% in Delhi and 7.5% in Chandigarh to 86% in Assam and 99.5%
in Tripura. The national figure is 46%. This means:

* Raw KSI is reliable **within a state over time** and **within a state across categories**,
  for example which causes produce the most serious casualties.
* Across states, we use **standardised KSI = killed + injured × national grievous share (0.463)**.
  States that over- or under-classify are flagged with `injury_classification_flag`.

## 3. Detecting under-reporting

**Premise.** Deaths are the best-recorded outcome: an FIR is mandatory and the 30-day rule
applies. In every complete crash record, injuries and damage-only crashes vastly outnumber
deaths. Where a police system records only serious cases, the record is "top-heavy": very few
injuries per death, almost no damage-only accidents, and very high deaths per 100 accidents.
We measure the shape of this pyramid.

| Indicator | What it signals | Fuller reporting when |
|---|---|---|
| `injured_per_death` | Non-fatal casualties recorded for each death | Higher |
| `accidents_per_death` | Crashes recorded for each death | Higher |
| `non_injury_acc_share_pct` | Share of damage-only crashes (Annex 7) | Higher |
| `minor_injury_acc_share_pct` | Share of crashes whose worst outcome is minor | Higher |
| `fatal_acc_share_pct`, `severity` | Top-heaviness | Lower |
| `severity_rear_side_collisions` | Severity in crash types little affected by hills or curves (a **terrain-neutral** check) | Lower |
| `severity_urban` | Severity in low-speed urban settings | Lower |
| `unknown_*_pct` (6 fields) | Data completeness: share recorded as "unknown/other" for violation, licence, vehicle age, load, time and victim age | Lower |
| `helmet_/seatbelt_inconsistency_flag` | Non-use deaths greater than the relevant occupant deaths | 0 |

**Composite `reporting_completeness_score` (0–100).** This is the percentile rank of the mean
z-score of log(injured per death), log(accidents per death) and log(1 + % damage-only crashes).
Only states with at least 100 deaths are scored, and the result is grouped into three tiers.
The minor-to-grievous ratio is deliberately excluded because it mostly reflects classification
practice (see §2).

**Expected-pyramid estimate.** The benchmark is the median injured-per-death ratio of the
top-quartile states (4.24 in 2024; HP, J&K, Karnataka, Kerala, MP, Puducherry, Tamil Nadu).
`injury_recording_ratio_pct` is the share of benchmark-expected injuries actually recorded, and
`implied_unrecorded_injuries` gives an order-of-magnitude gap.

**What can confound the score** (so these are always shown with the score):
* Genuinely more severe crashes, from high-speed highways or hill terrain where vehicles fall
  into gorges. Use `severity_rear_side_collisions` and `context_flag` (hilly states).
* Differences in what is registered as an "accident": some states register FIRs for damage-only
  crashes and others do not.
* Small numbers. UTs with fewer than 100 deaths are not scored.

**Validation once more years are added:**
* A state's score should be stable from year to year. A sudden jump suggests a change in
  recording practice, not in safety.
* Compare with **NCRB Accidental Deaths & Suicides in India**, an independent police
  compilation, and with **WHO/IHME modelled death estimates** (national only).
* After iRAD/eDAR rollout, check whether low-score states rise. That would confirm the score
  measures recording rather than real risk.

## 4. Other derived indicators (state_indicators_2024.csv)

These are grouped into:
* **Burden:** per-capita, per-vehicle and per-km rates.
* **Severity:** severity, KSI per 100 accidents, deaths per fatal accident.
* **Road mix:** NH/SH/other share and severity, NHAI vs State PWD severity.
* **Road users:** vulnerable road-user share; who kills pedestrians (Annex 29a); truck/bus involvement.
* **Behaviour:** over-speeding, drunk-driving, wrong-side and mobile-phone shares; unlicensed
  drivers; helmet and seat-belt non-use relative to the exposed group.
* **Infrastructure:** potholes/road works, overloading, vehicles older than 15 years.
* **Place and time:** rural share, urban vs rural severity, night share, seasonality, rain/fog.
* **People:** female share, share aged 18–35, child deaths.
* **Cities:** share of state accidents in million-plus cities.

## 5. Dashboard views (planned)

1. **India overview:** 1970–2024 trend (accidents, deaths, injuries, severity, rates). Plus a
   live counter: at the 2024 rate there is one death every 178 s and one accident every 65 s.
2. **State map and league table:** user picks the indicator and the normalisation (count, per
   lakh, per 10k vehicles, per 1,000 km). The reporting tier is always shown beside the rank.
3. **State profile:** all indicators against the national value and peer states.
4. **Reporting quality:** a pyramid chart per state, the score, and the confounder checks.
5. **Cross-tabs:** victim × impacting vehicle (29a–i), cause × road category (13C), month ×
   state, road user × NH agency (13B).
6. **Cities:** the 50 million-plus cities by cause, vehicle and junction.
7. **Trends (once older reports are added):** every indicator over time; changes in the state
   reporting score.

## 6. Multi-year consolidation (next step)

* Each edition carries three to four years of state history, and later editions may revise
  earlier figures. We keep every value with its `edition` and use the **latest edition** for
  each year in the consolidated series. Revisions are logged.
* Annexure numbers shift between editions, so `schemas.py` matches tables by title.
  For each edition we check the schema's column count against the PDF before parsing.
* State changes: J&K/Ladakh were split in 2019 and DNH and Daman & Diu merged in 2020. A
  harmonised `state_code` maps old units onto current ones, with combined series where needed.
* Each edition passes the same validation (column totals, NH+SH+other = all roads, cross-table
  identities, body-table cross-checks) before it is merged.
