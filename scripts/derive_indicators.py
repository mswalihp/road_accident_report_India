"""State-level indicators for 2024: fair (normalised) burden, KSI, risk factors, and reporting quality.

Outputs (data/processed/):
  state_indicators_2024.csv     one row per State/UT, ~70 indicators
  reporting_quality_2024.csv    under-reporting diagnostics + composite Reporting Completeness Score
  indicator_dictionary.csv      definition / formula / source / caveat for every indicator column

Usage: python scripts/derive_indicators.py
"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PRO = os.path.join(ROOT, "data", "processed")
REF = os.path.join(ROOT, "data", "reference")
Y = 2024

f = pd.read_csv(os.path.join(PRO, "facts_long.csv"), keep_default_na=False, low_memory=False)
f["value"] = pd.to_numeric(f["value"], errors="coerce")
core = pd.read_csv(os.path.join(PRO, "state_core.csv"))
states = pd.read_csv(os.path.join(REF, "states.csv"))
cities = pd.read_csv(os.path.join(PRO, "city_totals.csv"))

GEOS = list(states.state_code) + ["IN"]
DICT = []


def add(df, col, values, definition, formula, source, caveat=""):
    df[col] = values
    DICT.append(dict(indicator=col, definition=definition, formula=formula, source=source, caveat=caveat))


def s(source, metric, cat1=None, dim1=None, cat2=None, road=None, victim_group=None, year=Y):
    q = (f.source == source) & (f.metric == metric) & (f.year == year)
    for col, v in [("cat1", cat1), ("dim1", dim1), ("cat2", cat2), ("road_category", road),
                   ("victim_group", victim_group)]:
        if v is not None:
            q &= f[col] == v
    out = f[q].groupby("geo")["value"].sum()
    return out.reindex(GEOS)


def c(road, metric, year=Y):
    return core[(core.road_category == road) & (core.year == year)].set_index("geo")[metric].reindex(GEOS)


def safe_div(a, b, k=1.0):
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = k * a / b
    r[~np.isfinite(r)] = np.nan
    return r


ind = pd.DataFrame(index=GEOS)
ind.index.name = "geo"
meta = states.set_index("state_code")
ind["geo_name"] = [meta.state_name.get(g, "India") for g in GEOS]
ind["type"] = [meta.type.get(g, "Country") for g in GEOS]
ind["region"] = [meta.region.get(g, "") for g in GEOS]

# ---------------- 1. Counts ----------------------------------------------------------------
A = "All roads"
for m in ["accidents", "fatal_accidents", "killed", "injured", "grievous_injured", "minor_injured", "ksi"]:
    add(ind, m, c(A, m).values, f"Number of {m.replace('_', ' ')} (2024)", m, "Annex 2-5, 8",
        "Raw counts mostly reflect population size; use rates for comparison.")
add(ind, "population", c(A, "population").values, "Population 2024 (RGI projection, back-calculated)",
    "accidents / accidents_per_lakh_pop x 1e5 (inverse-variance combined)", "Annex 2-4",
    "Back-calculated; error < 1% for all States/UTs.")
add(ind, "vehicles_2022", c(A, "vehicles_2022").values, "Registered motor vehicles, 31 Mar 2022 (back-calculated)",
    "N / rate_per_10k_vehicles x 1e4", "Annex 2-4", "Latest year available in report is 2022.")
add(ind, "road_km_2022", c(A, "road_km_2022").values, "Total road length km, 2022 provisional (back-calculated)",
    "N / rate_per_10k_km x 1e4", "Annex 2-4", "Excludes JRY roads.")

# ---------------- 2. Fair (normalised) burden ----------------------------------------------
for m, label in [("accidents", "accidents"), ("killed", "deaths"), ("injured", "injured"),
                 ("grievous_injured", "grievously injured"), ("ksi", "killed or seriously injured")]:
    add(ind, f"{m}_per_lakh_pop", safe_div(ind[m], ind.population, 1e5), f"{label} per 100,000 population",
        f"{m} / population x 1e5", "Annex 2-4, 8", "")
    add(ind, f"{m}_per_10k_vehicles", safe_div(ind[m], ind.vehicles_2022, 1e4),
        f"{label} per 10,000 registered vehicles", f"{m}(2024) / vehicles(2022) x 1e4", "Annex 2-4, 8",
        "Uses 2022 vehicle stock: overstates 2024 rate by roughly the 2022-24 fleet growth; registration "
        "state != state of operation (e.g. Delhi/Chandigarh/Puducherry).")
    add(ind, f"{m}_per_1000km_road", safe_div(ind[m], ind.road_km_2022, 1e3),
        f"{label} per 1,000 km of road", f"{m}(2024) / road_km(2022) x 1e3", "Annex 2-4",
        "Total network length; rural roads dominate the denominator, so dense urban UTs score very high.")
add(ind, "killed_per_lakh_pop_2021", safe_div(c(A, "killed", 2021), c(A, "population", 2021), 1e5),
    "Deaths per 100,000 population, 2021", "", "Annex 3", "")
add(ind, "killed_per_lakh_pop_change_2021_24",
    ind.killed_per_lakh_pop - ind.killed_per_lakh_pop_2021,
    "Change in deaths per lakh population 2021->2024", "", "Annex 3", "")

# ---------------- 3. Severity & KSI ----------------------------------------------------------
add(ind, "severity", safe_div(ind.killed, ind.accidents, 100), "Deaths per 100 accidents", "100 x killed/accidents",
    "Annex 2-3", "High values can signal under-reporting of non-fatal crashes as well as genuinely severe crashes.")
add(ind, "ksi_per_100_acc", safe_div(ind.ksi, ind.accidents, 100), "Killed or seriously injured per 100 accidents",
    "100 x (killed + grievous)/accidents", "Annex 2, 3, 8", "")
add(ind, "killed_per_fatal_accident", safe_div(ind.killed, ind.fatal_accidents), "Deaths per fatal accident",
    "killed / fatal_accidents", "Annex 3, 5", "Higher = more multi-casualty crashes (buses, overloaded vehicles).")
add(ind, "grievous_share_of_injured_pct", safe_div(ind.grievous_injured, ind.injured, 100),
    "Grievous injuries as % of all injuries", "", "Annex 8", "")
nat_gs = float(ind.loc["IN", "grievous_injured"] / ind.loc["IN", "injured"])
add(ind, "ksi_standardised", ind.killed + ind.injured * nat_gs,
    "KSI with serious injuries standardised: killed + injured x national grievous share",
    f"killed + injured x {nat_gs:.3f}", "Annex 3, 4, 8",
    "Removes state differences in grievous/minor classification; assumes the national severity mix of injuries.")
add(ind, "ksi_standardised_per_lakh_pop", safe_div(ind.ksi_standardised, ind.population, 1e5),
    "Standardised KSI per 100,000 population", "", "Annex 3, 4, 8", "Preferred over raw KSI for cross-state ranking.")
add(ind, "deaths_share_of_ksi_pct", safe_div(ind.killed, ind.ksi, 100), "Deaths as % of KSI", "", "Annex 3, 8", "")

# ---------------- 4. Road category -----------------------------------------------------------
for road, short in [("National Highways", "nh"), ("State Highways", "sh"), ("Other roads", "other")]:
    add(ind, f"{short}_share_of_deaths_pct", safe_div(c(road, "killed"), ind.killed, 100),
        f"% of deaths on {road}", "", "Annex 3, 10, 15, 19", "")
    add(ind, f"{short}_severity", safe_div(c(road, "killed"), c(road, "accidents"), 100),
        f"Deaths per 100 accidents on {road}", "", "Annex 9-19", "")
for ag, short in [("NHAI", "nhai"), ("State PWD", "pwd")]:
    add(ind, f"nh_{short}_severity", safe_div(s("Annexure 13A", "killed", cat1=ag), s("Annexure 13A", "accidents", cat1=ag), 100),
        f"Deaths per 100 accidents on NH maintained by {ag}", "", "Annex 13A",
        "NH length by agency is not in the report, so only severity (not rate per km) can be compared.")

# ---------------- 5. Road users / vehicles -------------------------------------------------
ru = {"Pedestrians": "ped", "Bicycles": "cyc", "Two Wheelers": "tw", "Cars, Taxis, Vans & LMV": "car",
      "Trucks/Lorries": "truck", "Buses": "bus", "Auto Rickshaws": "auto"}
for cat, short in ru.items():
    k = s("Annexure 29", "killed", cat1=cat, cat2="Total")
    add(ind, f"{short}_deaths", k.values, f"{cat} (victims) killed", "", "Annex 29", "")
    add(ind, f"{short}_share_of_deaths_pct", safe_div(k, ind.killed, 100), f"{cat} as % of deaths", "", "Annex 29", "")
add(ind, "vru_share_of_deaths_pct",
    safe_div(ind.ped_deaths + ind.cyc_deaths + ind.tw_deaths, ind.killed, 100),
    "Vulnerable road users (pedestrians + cyclists + two-wheeler users) as % of deaths", "", "Annex 29", "")
add(ind, "ped_deaths_per_lakh_pop", safe_div(ind.ped_deaths, ind.population, 1e5), "Pedestrian deaths per lakh population",
    "", "Annex 29", "")
add(ind, "tw_deaths_per_lakh_pop", safe_div(ind.tw_deaths, ind.population, 1e5), "Two-wheeler deaths per lakh population",
    "", "Annex 29", "")
# who kills pedestrians
for cat, short in [("Trucks/Lorries", "truck"), ("Cars, Taxis, Vans & LMV", "car"), ("Two Wheelers", "tw"),
                   ("Others", "others")]:
    add(ind, f"ped_killed_by_{short}_pct",
        safe_div(s("Annexure 29a", "killed", cat2=cat), s("Annexure 29a", "killed", cat2="Total"), 100),
        f"% of pedestrian deaths where impacting vehicle was {cat}", "", "Annex 29(a)", "")
add(ind, "truck_bus_impacting_share_of_killed_pct",
    safe_div(s("Annexure 26", "killed", cat1="Trucks/Lorries") + s("Annexure 26", "killed", cat1="Buses"),
             s("Annexure 26", "killed", cat1="Total"), 100),
    "% of deaths where the impacting vehicle was a truck or bus", "", "Annex 26", "")

# ---------------- 6. Behaviour / causes ------------------------------------------------------
for cat, short in [("Over-speeding", "overspeed"), ("Drunken driving / alcohol & drugs", "drunk"),
                   ("Driving on wrong side", "wrongside"), ("Use of mobile phone", "mobile"),
                   ("Jumping red light", "redlight"), ("Others", "violation_other")]:
    add(ind, f"{short}_share_of_deaths_pct",
        safe_div(s("Annexure 35", "killed", cat1=cat), ind.killed, 100),
        f"% of deaths attributed to {cat}", "", "Annex 35",
        "Police-recorded cause from FIR; drunk driving in particular is widely under-recorded.")
add(ind, "overspeed_severity",
    safe_div(s("Annexure 35", "killed", cat1="Over-speeding"), s("Annexure 35", "accidents", cat1="Over-speeding"), 100),
    "Deaths per 100 over-speeding accidents", "", "Annex 35", "")
add(ind, "wrongside_severity",
    safe_div(s("Annexure 35", "killed", cat1="Driving on wrong side"), s("Annexure 35", "accidents", cat1="Driving on wrong side"), 100),
    "Deaths per 100 wrong-side accidents", "", "Annex 35", "")
add(ind, "unlicensed_share_of_acc_pct",
    safe_div(s("Annexure 36", "accidents", cat1="Without licence") + s("Annexure 36", "accidents", cat1="Learner's licence"),
             s("Annexure 36", "accidents", cat1="Total"), 100),
    "% of accidents where driver had no licence or only a learner's licence", "", "Annex 36", "")
helmet_k = s("Annexure 37", "killed", cat2="Driver") + s("Annexure 37", "killed", cat2="Passenger")
add(ind, "no_helmet_deaths", helmet_k.values, "Persons killed not wearing a helmet", "", "Annex 37", "")
add(ind, "no_helmet_share_of_tw_deaths_pct", safe_div(helmet_k, ind.tw_deaths, 100),
    "Helmet non-use deaths as % of two-wheeler deaths (proxy for non-compliance among fatalities)",
    "no_helmet_deaths / tw_deaths", "Annex 37, 29",
    "Values above 100% are internally inconsistent and indicate recording problems.")
belt_k = s("Annexure 38", "killed", cat2="Driver") + s("Annexure 38", "killed", cat2="Passenger")
add(ind, "no_seatbelt_deaths", belt_k.values, "Persons killed not wearing a seat belt", "", "Annex 38", "")
add(ind, "no_seatbelt_share_of_4w_deaths_pct",
    safe_div(belt_k, ind.car_deaths + ind.truck_deaths + ind.bus_deaths, 100),
    "Seat-belt non-use deaths as % of car/LMV + truck + bus occupant deaths", "", "Annex 38, 29",
    "Bus passengers usually have no belts; treat as indicative.")
add(ind, "hit_and_run_share_of_deaths_pct",
    safe_div(s("Annexure 20", "killed", cat1="Hit and run"), ind.killed, 100), "% of deaths in hit-and-run crashes",
    "", "Annex 20", "")
add(ind, "head_on_share_of_deaths_pct",
    safe_div(s("Annexure 20", "killed", cat1="Head on collision"), ind.killed, 100), "% of deaths in head-on collisions",
    "", "Annex 20", "")
add(ind, "potholes_roadworks_deaths",
    (s("Annexure 22", "killed", cat1="Pot holes") + s("Annexure 22", "killed", cat1="Ongoing road works/under construction")).values,
    "Deaths at potholes or road works", "", "Annex 22", "")
add(ind, "overloaded_share_of_deaths_pct",
    safe_div(s("Annexure 28", "killed", cat1="Overloaded/hanging"), s("Annexure 28", "killed", cat1="Total"), 100),
    "% of deaths involving overloaded vehicles", "", "Annex 28", "")
add(ind, "old_vehicle_share_of_deaths_pct",
    safe_div(s("Annexure 27", "killed", cat1="More than 15 years"),
             sum(s("Annexure 27", "killed", cat1=x) for x in ["Less than 5 years", "5-10 years", "10-15 years", "More than 15 years"]), 100),
    "% of deaths (with known vehicle age) involving vehicles >15 years old", "", "Annex 27", "")

# ---------------- 7. Place & time -----------------------------------------------------------
add(ind, "rural_share_of_deaths_pct", safe_div(s("Annexure 39", "killed", cat1="Rural"), s("Annexure 39", "killed", cat1="Total"), 100),
    "% of deaths in rural areas", "", "Annex 39", "")
add(ind, "rural_severity", safe_div(s("Annexure 39", "killed", cat1="Rural"), s("Annexure 39", "accidents", cat1="Rural"), 100),
    "Deaths per 100 accidents, rural", "", "Annex 39", "")
add(ind, "urban_severity", safe_div(s("Annexure 39", "killed", cat1="Urban"), s("Annexure 39", "accidents", cat1="Urban"), 100),
    "Deaths per 100 accidents, urban", "", "Annex 39", "")
night = sum(s("Annexure 42", "accidents", cat1=x) for x in ["18-21 (night)", "21-24 (night)", "00-03 (night)", "03-06 (night)"])
add(ind, "night_share_of_acc_pct", safe_div(night, s("Annexure 42", "accidents", cat1="Total"), 100),
    "% of accidents between 18:00 and 06:00", "", "Annex 42", "Deaths by time of day are not published.")
months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
mk = pd.concat([s("Annexure 41", "killed", cat1=m).rename(m) for m in months], axis=1)
add(ind, "peak_month_deaths", mk.idxmax(axis=1).values, "Month with most deaths", "", "Annex 41", "")
add(ind, "monthly_deaths_cv_pct", (100 * mk.std(axis=1) / mk.mean(axis=1)).values,
    "Seasonality: coefficient of variation of monthly deaths", "", "Annex 41", "")
add(ind, "rain_fog_share_of_deaths_pct",
    safe_div(s("Annexure 25", "killed", cat1="Rainy") + s("Annexure 25", "killed", cat1="Foggy & misty"), ind.killed, 100),
    "% of deaths in rain or fog", "", "Annex 25", "")

# ---------------- 8. People ----------------------------------------------------------------
tot_m = s("Annexure 30", "killed", cat1="Total", cat2="Male")
tot_f = s("Annexure 30", "killed", cat1="Total", cat2="Female")
add(ind, "female_share_of_deaths_pct", safe_div(tot_f, tot_m + tot_f, 100), "Women as % of deaths", "", "Annex 30", "")
young = sum(s("Annexure 30", "killed", cat1=b, cat2=x) for b in ["18-25", "25-35"] for x in ["Male", "Female"])
add(ind, "age_18_35_share_of_deaths_pct", safe_div(young, tot_m + tot_f, 100), "18-35 year-olds as % of deaths", "", "Annex 30", "")
child = sum(s("Annexure 30", "killed", cat1="<18", cat2=x) for x in ["Male", "Female"])
add(ind, "child_deaths", child.values, "Persons under 18 killed", "", "Annex 30", "")

# ---------------- 9. Cities -------------------------------------------------------------------
cy = cities[cities.year == Y].groupby("state_code")[["accidents", "killed"]].sum().reindex(GEOS)
cy.loc["IN"] = cities[cities.year == Y][["accidents", "killed"]].sum()
add(ind, "million_plus_city_share_of_acc_pct", safe_div(cy.accidents, ind.accidents, 100),
    "% of state accidents occurring in its million-plus cities", "", "Table 6.2, Annex 2", "")

ind = ind.reset_index()
ind.to_csv(os.path.join(PRO, "state_indicators_2024.csv"), index=False)

# =============================================================================================
# REPORTING QUALITY / UNDER-REPORTING
# =============================================================================================
rq = ind[["geo", "geo_name", "type", "region", "accidents", "killed", "injured", "grievous_injured",
          "minor_injured", "severity", "population"]].copy().set_index("geo")
DICT_RQ = []


def addq(col, values, definition, formula, direction, source):
    rq[col] = values
    DICT_RQ.append(dict(indicator=col, definition=definition, formula=formula, source=source,
                        caveat=f"Signals fuller reporting when {direction}"))


atype = {k: s("Annexure 7", "accidents", cat1=k) for k in ["Fatal", "Grievous injury", "Minor injury", "Non-injury", "Total"]}
addq("injured_per_death", safe_div(rq.injured, rq.killed), "Injured persons per death", "injured/killed", "HIGHER", "Annex 3,4")
addq("grievous_per_death", safe_div(rq.grievous_injured, rq.killed), "Grievously injured per death", "grievous/killed", "HIGHER", "Annex 3,8")
addq("minor_per_grievous", safe_div(rq.minor_injured, rq.grievous_injured), "Minor injuries per grievous injury",
     "minor/grievous", "HIGHER", "Annex 8")
addq("accidents_per_death", safe_div(rq.accidents, rq.killed), "Accidents per death", "accidents/killed", "HIGHER", "Annex 2,3")
addq("non_injury_acc_share_pct", safe_div(atype["Non-injury"], atype["Total"], 100),
     "% of recorded accidents with no injury (damage-only)", "", "HIGHER", "Annex 7")
addq("minor_injury_acc_share_pct", safe_div(atype["Minor injury"], atype["Total"], 100),
     "% of recorded accidents whose worst outcome is a minor injury", "", "HIGHER", "Annex 7")
addq("fatal_acc_share_pct", safe_div(atype["Fatal"], atype["Total"], 100), "% of recorded accidents that are fatal", "",
     "LOWER", "Annex 7")
# terrain-neutral severity: rear + side impacts
rs_k = s("Annexure 20", "killed", cat1="Hit from back") + s("Annexure 20", "killed", cat1="Hit from side")
rs_a = s("Annexure 20", "accidents", cat1="Hit from back") + s("Annexure 20", "accidents", cat1="Hit from side")
addq("severity_rear_side_collisions", safe_div(rs_k, rs_a, 100),
     "Deaths per 100 rear/side-impact accidents (crash type little affected by hills or curves)", "", "LOWER", "Annex 20")
addq("severity_urban", ind.set_index("geo").urban_severity, "Deaths per 100 urban accidents (low-speed setting)", "",
     "LOWER", "Annex 39")
# data completeness: share of 'unknown' answers
unk = pd.DataFrame({
    "violation_others": safe_div(s("Annexure 35", "accidents", cat1="Others"),
                                 sum(s("Annexure 35", "accidents", cat1=x) for x in
                                     ["Over-speeding", "Drunken driving / alcohol & drugs", "Driving on wrong side",
                                      "Jumping red light", "Use of mobile phone", "Others"]), 100),
    "licence_not_known": safe_div(s("Annexure 36", "accidents", cat1="Others (not known)"), s("Annexure 36", "accidents", cat1="Total"), 100),
    "vehicle_age_not_known": safe_div(s("Annexure 27", "accidents", cat1="Age not known"),
                                      sum(s("Annexure 27", "accidents", cat1=x) for x in
                                          ["Less than 5 years", "5-10 years", "10-15 years", "More than 15 years", "Age not known"]), 100),
    "load_not_known": safe_div(s("Annexure 28", "accidents", cat1="Not known"), s("Annexure 28", "accidents", cat1="Total"), 100),
    "time_unknown": safe_div(s("Annexure 42", "accidents", cat1="Unknown"), s("Annexure 42", "accidents", cat1="Total"), 100),
    "victim_age_not_known": safe_div(sum(s("Annexure 30", "killed", cat1="Age not known", cat2=x) for x in ["Male", "Female"]),
                                     tot_m + tot_f, 100),
}, index=GEOS)
for col in unk:
    addq(f"unknown_{col}_pct", unk[col].values, f"% recorded as unknown/other: {col.replace('_', ' ')}", "", "LOWER",
         "Annex 27,28,30,35,36,42")
addq("unknown_fields_mean_pct", unk.mean(axis=1).values, "Mean % 'unknown/other' across six recorded fields", "",
     "LOWER", "Annex 27,28,30,35,36,42")
addq("helmet_inconsistency_flag", (ind.set_index("geo").no_helmet_share_of_tw_deaths_pct > 100).astype(int),
     "1 if helmet non-use deaths exceed two-wheeler deaths (internal inconsistency)", "", "0", "Annex 29,37")
addq("seatbelt_inconsistency_flag", (ind.set_index("geo").no_seatbelt_share_of_4w_deaths_pct > 100).astype(int),
     "1 if seat-belt non-use deaths exceed car/LMV+truck+bus occupant deaths (internal inconsistency)", "", "0",
     "Annex 29,38")

# ---- Composite Reporting Completeness Score (RCS) -----------------------------------------
# Built only from "pyramid shape" measures, which do not depend on population or exposure:
#   more injured & damage-only crashes per death  => fuller reporting of non-fatal crashes.
# minor_per_grievous is NOT used: the grievous/minor split mostly reflects how each state classifies
# injuries (grievous share ranges from ~5% to ~100%), not how completely crashes are recorded.
comp = ["injured_per_death", "accidents_per_death", "non_injury_acc_share_pct"]
st = rq.drop(index="IN")
eligible = st.killed >= 100          # tiny UTs are too noisy to score
logs = {}
for col in comp:
    x = np.log1p(st[col].astype(float))
    z = (x - x[eligible].mean()) / x[eligible].std()
    logs[col] = z
zmean = pd.DataFrame(logs).mean(axis=1)
pct = zmean.rank(pct=True) * 100
rq.loc[st.index, "reporting_completeness_score"] = np.where(eligible, pct.round(0), np.nan)
DICT_RQ.append(dict(indicator="reporting_completeness_score",
                    definition="Composite 0-100 (percentile among States/UTs with >=100 deaths) of the mean z-score of "
                               "log(injured per death), log(accidents per death), "
                               "log(1+% damage-only accidents)",
                    formula="percentile(mean z)", source="Annex 2,3,4,7,8",
                    caveat="Relative, not absolute: 100 = best-reporting pattern among states, not 'complete'."))

# Expected-pyramid estimate: if a state reported non-fatal injuries at the rate of the best-reporting
# quartile (benchmark injured-per-death), how many injuries would it have recorded?
bench_states = st[eligible & (st.injured_per_death >= st[eligible].injured_per_death.quantile(0.75))]
bench = float(np.median(bench_states.injured_per_death))
exp_inj = rq.killed * bench
rq["benchmark_injured_per_death"] = round(bench, 2)
rq["expected_injured_at_benchmark"] = exp_inj.round(0)
rq["injury_recording_ratio_pct"] = np.minimum(100, 100 * rq.injured / exp_inj).round(1)
rq["implied_unrecorded_injuries"] = np.maximum(0, exp_inj - rq.injured).round(0)
DICT_RQ.append(dict(indicator="injury_recording_ratio_pct",
                    definition=f"Recorded injuries as % of what would be recorded at the benchmark ratio "
                               f"({bench:.2f} injured per death = median of top-quartile states: "
                               f"{', '.join(sorted(bench_states.index))})",
                    formula="min(100, injured / (killed x benchmark))", source="Annex 3,4",
                    caveat="Assumes deaths are well recorded (30-day rule, FIR mandatory) and that the true "
                           "injury:death ratio is similar across states; real differences in speed/terrain remain."))
DICT_RQ.append(dict(indicator="implied_unrecorded_injuries", definition="Injuries 'missing' versus the benchmark",
                    formula="max(0, killed x benchmark - injured)", source="Annex 3,4",
                    caveat="Illustrative order of magnitude only."))


def tier(r):
    if r.name == "IN":
        return "National reference"
    if pd.isna(r.reporting_completeness_score):
        return "Too few deaths to assess"
    if r.reporting_completeness_score >= 67:
        return "Fuller reporting pattern"
    if r.reporting_completeness_score >= 34:
        return "Partial reporting pattern"
    return "Mainly serious crashes recorded"


rq["reporting_tier"] = rq.apply(tier, axis=1)
gs = 100 * rq.grievous_injured / rq.injured
rq["grievous_share_of_injured_pct"] = gs.round(1)
rq["injury_classification_flag"] = np.select([gs < 15, gs > 85], ["Very few injuries classed grievous",
                                            "Almost all injuries classed grievous"], "")
DICT_RQ.append(dict(indicator="injury_classification_flag",
                    definition="Flags states whose grievous share of injuries is <15% or >85% (national 46%)",
                    formula="grievous/injured", source="Annex 8",
                    caveat="Grievous vs minor is classified very differently across states; KSI comparisons "
                           "between flagged states and others are unreliable."))
hilly = {"HP", "UK", "JK", "LA", "SK", "AR", "ML", "MZ", "NL", "MN", "TR"}
rq["context_flag"] = ["Hilly terrain: high severity may be genuine - compare rear/side-impact severity"
                      if g in hilly else "" for g in rq.index]
rq = rq.reset_index()
rq.to_csv(os.path.join(PRO, "reporting_quality_2024.csv"), index=False)

pd.DataFrame(DICT + DICT_RQ).to_csv(os.path.join(PRO, "indicator_dictionary.csv"), index=False)
print("indicators:", ind.shape, "reporting quality:", rq.shape, "benchmark injured/death:", round(bench, 2),
      "from", sorted(bench_states.index))
