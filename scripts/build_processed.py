"""Build clean, analysis-ready tables from the validated long extracts.

Outputs (data/processed/):
  facts_long.csv              every extracted value, tidy, with state/city names
  national_timeseries.csv     India 1970-2024 (Annexure 1 + Table 1.6), wide
  city_totals.csv             million-plus cities 2023-2024 (Table 6.2), wide
  state_denominators.csv      population 2021-24, vehicles 2022, road length 2022 per State/UT
  state_core.csv              State x year x road category: accidents, fatal, killed, injured, grievous,
                              minor, KSI and per-capita / per-vehicle / per-km rates
  ksi_by_dimension_2024.csv   State x dimension x category: accidents, killed, grievous, minor, KSI, rates

Usage: python scripts/build_processed.py <edition>
"""
import os, sys
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
INT, PRO, REF = (os.path.join(ROOT, "data", x) for x in ("interim", "processed", "reference"))


def load(edition):
    f = pd.read_csv(os.path.join(INT, f"annexures_long_{edition}_repaired.csv"), keep_default_na=False,
                    low_memory=False)
    f["value"] = pd.to_numeric(f["value"], errors="coerce")
    for c in ["dim1", "cat1", "dim2", "cat2", "victim_group", "note"]:
        f[c] = f[c].astype(str)
    n = pd.read_csv(os.path.join(INT, f"national_city_long_{edition}.csv"), keep_default_na=False)
    n["value"] = pd.to_numeric(n["value"], errors="coerce")
    return f, n


def names():
    s = pd.read_csv(os.path.join(REF, "states.csv"))
    m = dict(zip(s.state_code, s.state_name))
    m["IN"] = "India"
    return s, m


def g(f, source, metric, year=2024, road=None, **kw):
    q = (f.source == source) & (f.metric == metric) & (f.year == year)
    if road:
        q &= f.road_category == road
    for k, v in kw.items():
        q &= f[k] == v
    return f[q].set_index("geo")["value"]


# ------------------------------------------------------------------------------------------
def denominators(f, nat):
    """Back out denominators from the report's own rates.
    rate = N / D * k  =>  D = N / rate * k. Rates are printed to 1 decimal, so each estimate carries a
    rounding error of up to 0.05/rate (relative). We combine the accidents-, killed- and injured-based
    estimates with inverse-variance weights and report the resulting relative error bound."""
    out = []
    specs = [("population", "per_lakh_pop", 1e5, [2021, 2022, 2023, 2024]),
             ("registered_vehicles", "per_10k_vehicles", 1e4, [2022]),
             ("road_length_km", "per_10k_km_road", 1e4, [2022])]
    src = {"accidents": "Annexure 2", "killed": "Annexure 3", "injured": "Annexure 4"}
    for name, suffix, k, years in specs:
        for y in years:
            ests = []
            for base, s in src.items():
                N = g(f, s, base, y)
                R = g(f, s, f"{base}_{suffix}", y)
                df = pd.DataFrame({"N": N, "R": R}).dropna()
                df = df[(df.R > 0) & (df.N > 0)]
                df["est"] = df.N / df.R * k
                df["relerr"] = 0.05 / df.R
                df["base"] = base
                ests.append(df)
            e = pd.concat(ests).reset_index()
            e["w"] = 1 / e.relerr ** 2
            comb = e.groupby("geo").apply(lambda d: pd.Series({
                "value": np.average(d.est, weights=d.w),
                "rel_error_max": 1 / np.sqrt(d.w.sum()),
                "n_estimates": len(d)}), include_groups=False).reset_index()
            comb["denominator"] = name
            comb["year"] = y
            comb["method"] = f"back-calculated from {suffix} rates (Annex 2-4)"
            out.append(comb)
    d = pd.concat(out, ignore_index=True)
    # national reference values from Annexure 1
    ref = nat[(nat.source == "Annexure 1")]
    ref = ref.pivot_table(index="year", columns="metric", values="value")
    chk = []
    for name, col, mult in [("population", "population_000", 1000), ("registered_vehicles", "registered_vehicles_000", 1000)]:
        for y, grp in d[(d.denominator == name) & (d.geo != "IN")].groupby("year"):
            if y in ref.index and col in ref and not np.isnan(ref.loc[y, col]):
                chk.append(f"{name} {y}: sum of States/UTs {grp.value.sum():,.0f} vs Annexure 1 India "
                           f"{ref.loc[y, col] * mult:,.0f} ({grp.value.sum() / (ref.loc[y, col] * mult) - 1:+.2%})")
    return d, chk


# ------------------------------------------------------------------------------------------
def state_core(f, den):
    """State x year x road category core counts + rates."""
    rows = []
    roads = {"All roads": {"accidents": "Annexure 2", "killed": "Annexure 3", "injured": "Annexure 4",
                           "fatal_accidents": "Annexure 5"},
             "National Highways": {"accidents": "Annexure 9", "killed": "Annexure 10", "injured": "Annexure 11",
                                   "fatal_accidents": "Annexure 12"},
             "State Highways": {"accidents": "Annexure 14", "killed": "Annexure 15", "injured": "Annexure 16",
                                "fatal_accidents": "Annexure 17"},
             "Other roads": {"accidents": "Annexure 19", "killed": "Annexure 19", "injured": "Annexure 19",
                             "fatal_accidents": "Annexure 19"}}
    for road, srcs in roads.items():
        for met, s in srcs.items():
            q = f[(f.source == s) & (f.metric == met) & (f.road_category == road) & (f.dim1 == "")]
            for r in q.itertuples():
                rows.append((r.geo, r.year, road, met, r.value))
    # grievous / minor 2024
    for road, s in [("All roads", "Annexure 8"), ("National Highways", "Annexure 13"),
                    ("State Highways", "Annexure 18")]:
        for met in ["grievous_injured", "minor_injured"]:
            for geo, v in g(f, s, met, road=road).items():
                rows.append((geo, 2024, road, met, v))
    c = pd.DataFrame(rows, columns=["geo", "year", "road_category", "metric", "value"])
    w = c.pivot_table(index=["geo", "year", "road_category"], columns="metric", values="value").reset_index()
    # Other roads grievous/minor = All - NH - SH (2024)
    for met in ["grievous_injured", "minor_injured"]:
        a = w[(w.road_category == "All roads") & (w.year == 2024)].set_index("geo")[met]
        nh = w[(w.road_category == "National Highways") & (w.year == 2024)].set_index("geo")[met]
        sh = w[(w.road_category == "State Highways") & (w.year == 2024)].set_index("geo")[met].reindex(a.index).fillna(0)
        oth = a - nh - sh
        m = (w.road_category == "Other roads") & (w.year == 2024)
        w.loc[m, met] = w.loc[m, "geo"].map(oth)
    w["ksi"] = w.killed + w.grievous_injured            # killed or seriously injured
    w["severity_killed_per_100_acc"] = 100 * w.killed / w.accidents
    w["fatal_accident_share_pct"] = 100 * w.fatal_accidents / w.accidents
    w["killed_per_fatal_accident"] = w.killed / w.fatal_accidents
    w["ksi_per_100_acc"] = 100 * w.ksi / w.accidents
    w["grievous_share_of_injured_pct"] = 100 * w.grievous_injured / w.injured
    # denominators
    pop = den[den.denominator == "population"].set_index(["geo", "year"]).value
    veh = den[(den.denominator == "registered_vehicles")].set_index("geo").value
    km = den[(den.denominator == "road_length_km")].set_index("geo").value
    w["population"] = [pop.get((a, b), np.nan) for a, b in zip(w.geo, w.year)]
    w["vehicles_2022"] = w.geo.map(veh)
    w["road_km_2022"] = w.geo.map(km)
    for met in ["accidents", "killed", "injured", "grievous_injured", "ksi", "fatal_accidents"]:
        w[f"{met}_per_lakh_pop"] = w[met] / w.population * 1e5
        w[f"{met}_per_10k_vehicles_2022base"] = w[met] / w.vehicles_2022 * 1e4
        if True:
            # road length is total road network; only meaningful for All roads
            w[f"{met}_per_1000km_road_2022base"] = np.where(w.road_category == "All roads",
                                                            w[met] / w.road_km_2022 * 1e3, np.nan)
    # share of state total by road category
    tot = w[w.road_category == "All roads"].set_index(["geo", "year"])
    for met in ["accidents", "killed", "ksi"]:
        w[f"{met}_share_of_state_pct"] = [100 * v / tot[met].get((a, b), np.nan) for v, a, b in zip(w[met], w.geo, w.year)]
    return w


# ------------------------------------------------------------------------------------------
def ksi_by_dimension(f):
    keep = f[(f.year == 2024) & (f.dim1 != "") &
             f.metric.isin(["accidents", "killed", "grievous_injured", "minor_injured", "injured"]) &
             (f.geo_type.isin(["state", "india", "city"]))]
    idx = ["source", "geo_type", "geo", "road_category", "dim1", "cat1", "dim2", "cat2", "victim_group"]
    w = keep.pivot_table(index=idx, columns="metric", values="value", aggfunc="first").reset_index()
    if "injured" in w:
        w["injured"] = w["injured"].fillna(w.get("grievous_injured") + w.get("minor_injured"))
    w = w[w.killed.notna() & w.grievous_injured.notna()].copy()
    w["ksi"] = w.killed + w.grievous_injured
    w["severity_killed_per_100_acc"] = 100 * w.killed / w.accidents
    w["ksi_per_100_acc"] = 100 * w.ksi / w.accidents
    # share of the state's total for that dimension (excluding 'Total' categories)
    body = w[~w.cat1.isin(["Total"]) & ~w.cat2.isin(["Total"])]
    tot = body.groupby(["source", "geo", "road_category", "dim1", "dim2", "cat2"])[["accidents", "killed", "ksi"]].transform("sum")
    for m in ["accidents", "killed", "ksi"]:
        w.loc[body.index, f"{m}_share_pct"] = 100 * body[m] / tot[m]
    return w


def main(edition):
    os.makedirs(PRO, exist_ok=True)
    f, n = load(edition)
    states, nm = names()
    cities = pd.read_csv(os.path.join(REF, "cities.csv"))
    cstate = dict(zip(cities.city_name, cities.state_code))

    # facts_long
    f2 = f.copy()
    f2["geo_name"] = np.where(f2.geo_type == "city", f2.geo, f2.geo.map(nm))
    f2["state_code"] = np.where(f2.geo_type == "city", f2.geo.map(cstate), f2.geo)
    cols = ["edition", "source", "pdf_page", "geo_type", "geo", "geo_name", "state_code", "year", "road_category",
            "dim1", "cat1", "dim2", "cat2", "victim_group", "metric", "value", "note"]
    f2[cols].sort_values(["source", "geo", "year", "metric"]).to_csv(os.path.join(PRO, "facts_long.csv"), index=False)

    # national
    nat = n[n.geo_type == "india"].pivot_table(index="year", columns="metric", values="value").reset_index()
    nat["population"] = nat.pop("population_000") * 1000
    nat["registered_vehicles"] = nat.pop("registered_vehicles_000") * 1000
    nat.to_csv(os.path.join(PRO, "national_timeseries.csv"), index=False)

    # cities
    ct = n[n.geo_type == "city"].pivot_table(index=["geo", "year"], columns="metric", values="value").reset_index()
    ct = ct.rename(columns={"geo": "city"})
    ct["state_code"] = ct.city.map(cstate)
    ct["severity_killed_per_100_acc"] = 100 * ct.killed / ct.accidents
    ct.to_csv(os.path.join(PRO, "city_totals.csv"), index=False)

    den, chk = denominators(f, n)
    den["geo_name"] = den.geo.map(nm)
    den[["geo", "geo_name", "denominator", "year", "value", "rel_error_max", "n_estimates", "method"]] \
        .to_csv(os.path.join(PRO, "state_denominators.csv"), index=False)
    print("\n".join(chk))

    core = state_core(f, den)
    core.insert(1, "geo_name", core.geo.map(nm))
    core.to_csv(os.path.join(PRO, "state_core.csv"), index=False)

    k = ksi_by_dimension(f)
    k.insert(3, "geo_name", np.where(k.geo_type == "city", k.geo, k.geo.map(nm)))
    k.to_csv(os.path.join(PRO, "ksi_by_dimension_2024.csv"), index=False)
    print("rows: facts", len(f2), "core", len(core), "ksi_by_dim", len(k), "denominators", len(den))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2024")
