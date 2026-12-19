"""Build the single compact JSON file the dashboard reads: data/dashboard/dashboard_data.json

Reads the processed CSVs (no PDF needed) so it can be re-run whenever new editions are added.
Usage: python scripts/build_dashboard_data.py
"""
import json, os
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PRO = os.path.join(ROOT, "data", "processed")
OUT = os.path.join(ROOT, "data", "dashboard")
os.makedirs(OUT, exist_ok=True)


def clean(v):
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if (v is None or np.isnan(v)) else round(float(v), 3)
    return v


def records(df, cols):
    return [{c: clean(r[c]) for c in cols} for _, r in df[cols].iterrows()]


# ---- national ------------------------------------------------------------------------------
nat = pd.read_csv(os.path.join(PRO, "national_timeseries.csv"))
ncols = ["year", "accidents", "killed", "injured", "fatal_accidents", "population", "registered_vehicles",
         "road_length_km", "accidents_per_lakh_pop", "killed_per_lakh_pop", "injured_per_lakh_pop",
         "killed_per_10k_vehicles", "killed_per_10k_km_road"]
national = records(nat.sort_values("year"), ncols)

# ---- states ----------------------------------------------------------------------------------
ind = pd.read_csv(os.path.join(PRO, "state_indicators_2024.csv"))
rq = pd.read_csv(os.path.join(PRO, "reporting_quality_2024.csv"))
rq_cols = ["geo", "reporting_completeness_score", "reporting_tier", "injury_recording_ratio_pct",
           "implied_unrecorded_injuries", "injured_per_death", "accidents_per_death", "non_injury_acc_share_pct",
           "severity_rear_side_collisions", "severity_urban", "unknown_fields_mean_pct", "context_flag",
           "injury_classification_flag", "benchmark_injured_per_death", "grievous_per_death"]
st = ind.merge(rq[rq_cols], on="geo", how="left")
keep = [c for c in st.columns if c not in ("type_x",)]
st = st[keep]
scols = list(st.columns)
states = records(st, scols)
for s in states:                      # NaN-valued text columns -> None
    for k in ("context_flag", "injury_classification_flag", "peak_month_deaths"):
        if s.get(k) in ("", "nan"):
            s[k] = None

# ---- state x year x road category --------------------------------------------------------------
core = pd.read_csv(os.path.join(PRO, "state_core.csv"))
ccols = ["geo", "year", "road_category", "accidents", "fatal_accidents", "killed", "injured", "grievous_injured",
         "minor_injured", "population"]
state_core = records(core[ccols], ccols)

# ---- breakdowns ------------------------------------------------------------------------------
k = pd.read_csv(os.path.join(PRO, "ksi_by_dimension_2024.csv"), keep_default_na=False)
k = k[(k.geo_type.isin(["state", "india"])) & (k.road_category == "All roads") & (k.dim2 == "")]
k = k[~k.cat1.isin(["Total"])]
# Annexures 44-50 are the million-plus-city tables; their city total is also coded "IN", so keep them out
CITY_ANNEX = {f"Annexure {n}" for n in range(44, 51)}
k = k[~k.source.isin(CITY_ANNEX)]
bd = k[["geo", "dim1", "cat1", "accidents", "killed", "grievous_injured", "minor_injured"]].copy()

f = pd.read_csv(os.path.join(PRO, "facts_long.csv"), keep_default_na=False, low_memory=False)
f["value"] = pd.to_numeric(f["value"], errors="coerce")
f = f[f.geo_type.isin(["state", "india"]) & ~f.source.isin(CITY_ANNEX)]

# victims by road-user category (killed only), sex = Total
v = f[(f.source == "Annexure 29") & (f.dim1 == "victim_road_user") & (f.cat2 == "Total") & (f.metric == "killed")]
v = v.rename(columns={"value": "killed", "cat1": "cat1"})[["geo", "dim1", "cat1", "killed"]]
# age group (All victims, both sexes)
a = f[(f.source == "Annexure 30") & (f.metric == "killed") & (f.cat1 != "Total")]
a = a.groupby(["geo", "cat1"], as_index=False)["value"].sum().rename(columns={"value": "killed"})
a["dim1"] = "age_group"
# time of day (accidents only)
t = f[(f.source == "Annexure 42") & (f.metric == "accidents") & (~f.cat1.isin(["Total"]))]
t = t.rename(columns={"value": "accidents"})[["geo", "dim1", "cat1", "accidents"]]
# driver licence (accidents only)
lic = f[(f.source == "Annexure 36") & (f.metric == "accidents") & (f.cat1 != "Total")]
lic = lic.rename(columns={"value": "accidents"})[["geo", "dim1", "cat1", "accidents"]]
bd = pd.concat([bd, v, a, t, lic], ignore_index=True, sort=False)
bd = bd[~bd.dim1.isin(["safety_device_not_used"])]
order = ["traffic_violation", "impacting_vehicle", "victim_road_user", "collision_type", "road_feature",
         "road_environment", "weather", "junction_type", "traffic_control", "vehicle_age", "load_condition",
         "driver_licence", "age_group", "area", "month", "time_of_day"]
bd["dim1"] = bd["dim1"].astype(str)
bd = bd[bd.dim1.isin(order)]
bcols = ["geo", "dim1", "cat1", "accidents", "killed", "grievous_injured", "minor_injured"]
breakdowns = []
for _, r in bd[bcols].iterrows():
    breakdowns.append([r.geo, r.dim1, r.cat1] + [clean(r[c]) for c in bcols[3:]])

# ---- victim x impacting-vehicle -----------------------------------------------------------------
x = f[f.source.str.match(r"Annexure 29[a-i]$") & (f.metric == "killed")]
crosstab = [[r.geo, r.cat1, r.cat2, clean(r.value)] for r in x.itertuples()]

# ---- cities --------------------------------------------------------------------------------------
c = pd.read_csv(os.path.join(PRO, "city_totals.csv"))
cities = records(c, ["city", "state_code", "year", "accidents", "killed", "injured"])

meta = dict(edition=int(f.edition.max()), years=[int(nat.year.min()), int(nat.year.max())],
            source="Ministry of Road Transport & Highways (MoRTH), Road Accidents in India",
            breakdown_columns=bcols, crosstab_columns=["geo", "victim", "impacting_vehicle", "killed"],
            dim_order=order)
out = dict(meta=meta, national=national, states=states, state_core=state_core, breakdowns=breakdowns,
           crosstab=crosstab, cities=cities)
path = os.path.join(OUT, "dashboard_data.json")
with open(path, "w") as fh:
    json.dump(out, fh, separators=(",", ":"), allow_nan=False)
print(path, round(os.path.getsize(path) / 1024), "KB;", len(states), "states", len(breakdowns), "breakdown rows",
      len(crosstab), "crosstab rows")
