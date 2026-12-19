"""Extract national long-run series and million-plus city totals.

  * Annexure 1  - accidents, killed, injured, population, vehicles, road length and rates (1970-2024)
  * Table 1.6   - fatal accidents (2005-2024)
  * Table 6.2   - million-plus cities: accidents, killed, injured (2023, 2024)

Usage: python scripts/extract_national.py <report.pdf> <edition> <out_dir>
"""
import csv, re, subprocess, sys, os

sys.path.insert(0, os.path.dirname(__file__))
from extract_annexures import load_refs, norm

A1_COLS = ["accidents", "killed", "injured", "population_000", "registered_vehicles_000", "road_length_km",
           "accidents_per_lakh_pop", "accidents_per_10k_vehicles", "accidents_per_10k_km_road",
           "killed_per_lakh_pop", "killed_per_10k_vehicles", "killed_per_10k_km_road",
           "injured_per_lakh_pop", "injured_per_10k_vehicles", "injured_per_10k_km_road"]


def num(t):
    t = re.sub(r"[#*]|\(P\)", "", t).replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def find_page(pages, *needles):
    for i, p in enumerate(pages):
        if all(n in p for n in needles):
            return i
    raise ValueError(needles)


def main(pdf, edition, outdir):
    pages = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout.split("\f")
    rows = []

    # Annexure 1
    pi = find_page(pages, "Road Accidents, Persons Killed and Injured: 1970", "Annexure 1")
    for l in pages[pi].split("\n"):
        toks = l.split()
        if not toks or not re.fullmatch(r"(19|20)\d\d", toks[0]):
            continue
        year = int(toks[0])
        vals = [num(t) for t in toks[1:] if t != "*"]
        vals = [v for v in vals if v is not None]
        if len(vals) == 15:
            cols = A1_COLS
        elif len(vals) == 7:   # recent years: vehicles & road length not yet available
            cols = ["accidents", "killed", "injured", "population_000",
                    "accidents_per_lakh_pop", "killed_per_lakh_pop", "injured_per_lakh_pop"]
        else:
            print("Annexure 1: skipped row", year, len(vals))
            continue
        flag = "1971 data" if "#" in l and year == 1970 else ""
        for c, v in zip(cols, vals):
            rows.append(dict(edition=edition, source="Annexure 1", geo_type="india", geo="IN", year=year,
                             metric=c, value=v, note=flag))

    # Table 1.6 fatal accidents
    for pi in [i for i, p in enumerate(pages) if "Table 1.6" in p or "table 1.6 contd" in p.lower()]:
        for l in pages[pi].split("\n"):
            m = re.match(r"\s*((?:19|20)\d\d)\s+([\d,]+)\s+([\d,]+)\s*\(([\d.]+)\)\s+([\d,]+)\s+([\d,]+)\s+([\d.]+)\s*$", l)
            if m:
                y = int(m.group(1))
                for c, g in [("fatal_accidents", 3), ("fatal_accident_share_pct", 4), ("severity", 7)]:
                    rows.append(dict(edition=edition, source="Table 1.6", geo_type="india", geo="IN", year=y,
                                     metric=c, value=num(m.group(g)), note=""))

    # Table 6.2 cities
    _, _, cnames = load_refs()
    pi = find_page(pages, "Table 6.2:", "Agra", "Ahmedabad")
    seen = 0
    for p in (pi, pi + 1):
        for l in pages[p].split("\n"):
            m = re.match(r"\s*(\d+)\s+(.+?)\s{2,}([\d,]+(?:\s+[\d,]+){11})\s*$", l)
            if not m:
                continue
            name = m.group(2).strip()
            city = cnames.get(norm(name)) or cnames.get(norm(re.sub(r"\(.*\)", "", name)))
            if city is None:
                print("unmatched city", name)
                continue
            v = [num(t) for t in m.group(3).split()]
            spec = [("accidents", 2023), ("accidents", 2024), ("accidents_rank", 2023), ("accidents_rank", 2024),
                    ("killed", 2023), ("killed", 2024), ("killed_rank", 2023), ("killed_rank", 2024),
                    ("injured", 2023), ("injured", 2024), ("injured_rank", 2023), ("injured_rank", 2024)]
            for (met, y), val in zip(spec, v):
                rows.append(dict(edition=edition, source="Table 6.2", geo_type="city", geo=city, year=y,
                                 metric=met, value=val, note=""))
            seen += 1
    print("Table 6.2 cities:", seen)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, f"national_city_long_{edition}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "values")


if __name__ == "__main__":
    main(*sys.argv[1:4])
