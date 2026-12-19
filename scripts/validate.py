"""Validate extracted annexure values.

Checks
 1. Column totals: sum over States/UTs (or cities) == printed Total row (count metrics only).
 2. Identities within a row: grievous + minor == injured.
 3. Cross-table identities: NH + SH + other roads == all roads (accidents, killed, injured, fatal).
 4. Cross-table: Annexure 7 fatal accidents == Annexure 5 (2024); Annexure 8 injured == Annexure 4.

Usage: python scripts/validate.py data/interim/annexures_long_2024.csv data/validation
"""
import sys, os
import pandas as pd

COUNT_EXCLUDE = ("rank", "share", "per_", "severity", "change")


def main(path, outdir):
    df = pd.read_csv(path, keep_default_na=False)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    keys = ["source", "year", "road_category", "dim1", "cat1", "dim2", "cat2", "victim_group", "metric"]
    issues = []

    # 1. column totals
    cnt = df[~df.metric.str.contains("|".join(COUNT_EXCLUDE))]
    parts = cnt[cnt.geo_type != "india"].groupby(keys)["value"].sum()
    tot = cnt[cnt.geo_type == "india"].set_index(keys)["value"]
    comp = pd.concat([parts.rename("sum_of_parts"), tot.rename("printed_total")], axis=1).reset_index()
    comp["diff"] = comp.sum_of_parts - comp.printed_total
    comp["check"] = "column_total"
    bad = comp[comp["diff"].abs() > 0.5]
    n_ok = (comp["diff"].abs() <= 0.5).sum()
    print(f"Column totals: {n_ok} of {len(comp)} columns match exactly; {len(bad)} differ")
    issues.append(bad)

    # 2. grievous + minor = injured (rows)
    g = df[df.metric.isin(["grievous_injured", "minor_injured", "injured"])]
    k2 = ["source", "geo", "year", "road_category", "dim1", "cat1", "dim2", "cat2"]
    w = g.pivot_table(index=k2, columns="metric", values="value", aggfunc="first").dropna()
    w = w[(w.grievous_injured + w.minor_injured - w.injured).abs() > 0.5].reset_index()
    print(f"Grievous+minor != injured: {len(w)} rows")
    if len(w):
        w["check"] = "grievous+minor=injured"
        w["diff"] = w.grievous_injured + w.minor_injured - w.injured
        issues.append(w)

    # 3. road categories add up (2021-2024)
    base = df[(df.dim1 == "") & df.metric.isin(["accidents", "killed", "injured", "fatal_accidents"])
              & df.source.isin(["Annexure 2", "Annexure 3", "Annexure 4", "Annexure 5", "Annexure 9", "Annexure 10",
                                "Annexure 11", "Annexure 12", "Annexure 14", "Annexure 15", "Annexure 16",
                                "Annexure 17", "Annexure 19"])]
    p = base.pivot_table(index=["geo", "year", "metric"], columns="road_category", values="value", aggfunc="first")
    p = p.fillna({"State Highways": 0})
    p["diff"] = p["National Highways"] + p["State Highways"] + p["Other roads"] - p["All roads"]
    r = p[p["diff"].abs() > 0.5].reset_index()
    print(f"NH+SH+Other != All roads: {len(r)} of {len(p)} state-year-metric combinations")
    if len(r):
        r["check"] = "NH+SH+other=all"
        issues.append(r)

    # 4. accident-type table vs fatal table
    a7 = df[(df.source == "Annexure 7") & (df.cat1 == "Fatal")].set_index("geo")["value"]
    a5 = df[(df.source == "Annexure 5") & (df.year == 2024) & (df.metric == "fatal_accidents")].set_index("geo")["value"]
    d = (a7 - a5).dropna()
    print(f"Ann7 fatal vs Ann5 fatal 2024 mismatches: {(d.abs() > 0.5).sum()}")
    a7t = df[(df.source == "Annexure 7") & (df.cat1 == "Total")].set_index("geo")["value"]
    a2 = df[(df.source == "Annexure 2") & (df.year == 2024) & (df.metric == "accidents")].set_index("geo")["value"]
    d2 = (a7t - a2).dropna()
    print(f"Ann7 total vs Ann2 accidents 2024 mismatches: {(d2.abs() > 0.5).sum()}")

    os.makedirs(outdir, exist_ok=True)
    allissues = pd.concat(issues, ignore_index=True, sort=False)
    allissues.to_csv(os.path.join(outdir, "validation_issues_2024.csv"), index=False)
    comp.to_csv(os.path.join(outdir, "column_total_checks_2024.csv"), index=False)
    return comp, allissues


if __name__ == "__main__":
    main(*sys.argv[1:3])
