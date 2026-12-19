"""Extract State/UT and million-plus-city annexures from a MoRTH 'Road Accidents in India' PDF.

Usage:  python scripts/extract_annexures.py <report.pdf> <edition_year> <out_dir>

Approach
  * pdftotext -layout keeps every table cell at a stable horizontal position.
  * Each annexure page has a row of column numbers ("1 2 3 ... n"). Values in a data row are
    assigned to the column whose number sits horizontally closest, so blank cells do not shift
    later values. When the count of values equals the count of columns, they are assigned in order.
  * Rows are matched to States/UTs (or cities) by name, falling back to serial number when a long
    name wraps over several lines.
  * Output is one tidy long table; validate.py then checks every column against the printed Total.
"""
import csv, re, subprocess, sys, os
from collections import defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from schemas import ANNEXURES, TITLES

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "data", "reference")
NUM = re.compile(r"^-?[\d,]+(\.\d+)?$")


def norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


def load_refs():
    states = list(csv.DictReader(open(os.path.join(REF, "states.csv"))))
    by_sno = {int(r["sno_2024"]): r["state_code"] for r in states}
    names = {norm(r["state_name"]): r["state_code"] for r in states}
    for r in csv.DictReader(open(os.path.join(REF, "state_aliases.csv"))):
        names[norm(r["alias"])] = r["state_code"]
    cities = list(csv.DictReader(open(os.path.join(REF, "cities.csv"))))
    cnames = {norm(r["city_name"]): r["city_name"] for r in cities}
    extra = {"allahabadprayagraj": "Allahabad (Prayagraj)", "allahabad": "Allahabad (Prayagraj)",
             "prayagraj": "Allahabad (Prayagraj)", "mallapuram": "Malappuram",
             "vijayawadacity": "Vijayawada", "vishakhapatnam": "Visakhapatnam",
             "bangalore": "Bengaluru", "trivandrum": "Thiruvananthapuram", "asansoldurgapur": "Asansol Durgapur",
             "durgapurasansol": "Asansol Durgapur", "tiruchirapalli": "Tiruchirappalli",
             "greatermumbai": "Mumbai", "cochin": "Kochi", "calicut": "Kozhikode"}
    cnames.update(extra)
    return by_sno, names, cnames


def page_texts(pdf):
    out = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    return out.split("\f")


def tokens_with_pos(line):
    return [(m.group(), m.start(), m.end()) for m in re.finditer(r"\S+", line)]


def find_colnum_line(lines):
    """Return (index, {colno: centre_position}) of the row of column numbers."""
    for i, l in enumerate(lines):
        toks = tokens_with_pos(l)
        if len(toks) >= 4 and all(t[0].isdigit() for t in toks):
            nums = [int(t[0]) for t in toks]
            if all(b == a + 1 for a, b in zip(nums[2:], nums[3:])) and all(b > a for a, b in zip(nums, nums[1:])) \
                    and nums[0] < 100 and (nums[0] == 1 or nums[2] - nums[1] == 1):
                return i, {int(t): (s + e) / 2 for t, s, e in toks}
    raise ValueError("column-number row not found")


def parse_value(tok):
    t = tok.replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def parse_page(text, geo, ncols_expected_first, by_sno, names, cnames):
    lines = text.split("\n")
    ci, colpos = find_colnum_line(lines)
    data_cols = sorted(c for c in colpos if c >= 3)
    rows = []
    pending_name = []
    for l in lines[ci + 1:]:
        toks = tokens_with_pos(l)
        if not toks:
            continue
        words = [t for t in toks if not NUM.match(t[0]) and t[0] not in ("-", "--", "NA", "*")]
        nums = [t for t in toks if NUM.match(t[0]) or t[0] in ("-", "--", "NA")]
        first = toks[0][0]
        is_total = first.lower().startswith("total") or first.lower() in ("all", "india", "national")
        lead_sno = first.isdigit() and toks[0][1] < colpos.get(2, 30) - 2
        if not (lead_sno or is_total):
            # possible wrapped-name fragment
            if words and not nums and len(words) <= 4:
                pending_name.append(" ".join(w[0] for w in words))
            continue
        if is_total:
            key = "TOTAL"
            valtoks = [t for t in nums]
        else:
            sno = int(first)
            valtoks = [t for t in nums if t is not toks[0]]
            name = " ".join(w[0] for w in words)
            if geo == "state":
                code = names.get(norm(name)) if name else None
                if code is None and name:
                    # partial (wrapped) name: prefix match
                    cands = [c for n, c in names.items() if n.startswith(norm(name)) or norm(name).startswith(n)]
                    code = cands[0] if cands else None
                if code is None:
                    code = by_sno.get(sno)
                elif by_sno.get(sno) != code:
                    print(f"   ! S.No {sno} name '{name}' -> {code} (serial says {by_sno.get(sno)}); using name")
                key = code
            else:
                full = (name or " ".join(pending_name))
                key = cnames.get(norm(full))
                if key is None:
                    cands = [v for n, v in cnames.items() if n.startswith(norm(full)[:6])]
                    key = cands[0] if cands else f"UNMATCHED:{full}"
            pending_name = []
        if not valtoks:
            continue
        rows.append((key, valtoks))
    # learn each column's right edge from rows where every cell is filled
    edges = defaultdict(list)
    for key, valtoks in rows:
        if len(valtoks) == len(data_cols):
            for c, t in zip(data_cols, valtoks):
                edges[c].append(t[2])
    redge = {c: (sorted(v)[len(v) // 2] if v else colpos[c] + 2) for c, v in ((c, edges[c]) for c in data_cols)}
    out = []
    for key, valtoks in rows:
        assign = {}
        if len(valtoks) == len(data_cols):
            for c, t in zip(data_cols, valtoks):
                assign[c] = t[0]
        else:
            for t in valtoks:
                c = min(data_cols, key=lambda k: abs(redge[k] - t[2]))
                if c in assign:
                    assign[f"{c}_dup"] = t[0]
                assign[c] = t[0]
        out.append((key, assign, [t[0] for t in valtoks]))
    return data_cols, out


def main(pdf, edition, outdir):
    by_sno, names, cnames = load_refs()
    pages = page_texts(pdf)
    out, log, rowtok = [], [], []
    for ann, (geo, pnums, builder) in ANNEXURES.items():
        schema = builder()
        allcols = []
        merged = defaultdict(dict)
        for p in pnums:
            cols, rows = parse_page(pages[p - 1], geo, None, by_sno, names, cnames)
            allcols += cols
            for key, assign, seq in rows:
                merged[key].update({k: v for k, v in assign.items()})
                rowtok.append(dict(edition=edition, source=f"Annexure {ann}", pdf_page=p, geo=key,
                                   n_tokens=len(seq), n_cols=len(cols), tokens=" ".join(seq)))
        if len(allcols) != len(schema):
            log.append(f"Annexure {ann}: schema has {len(schema)} cols but PDF has {len(allcols)}")
            print(log[-1])
            continue
        colmap = dict(zip(allcols, schema))
        nrows = 0
        for key, vals in merged.items():
            for c, raw in vals.items():
                if isinstance(c, str):
                    log.append(f"Annexure {ann} {key}: column collision near col {c} ({raw})")
                    continue
                spec = colmap[c]
                v = parse_value(raw)
                out.append(dict(edition=edition, source=f"Annexure {ann}", geo_type=geo if key != "TOTAL" else "india",
                                geo=key if key != "TOTAL" else "IN", year=spec["year"], road_category=spec["road"],
                                dim1=spec["dim1"], cat1=spec["cat1"], dim2=spec["dim2"], cat2=spec["cat2"],
                                victim_group=spec.get("victim_group", ""), metric=spec["metric"],
                                value=v if v is not None else "", raw=raw, pdf_page=pnums[0]))
            nrows += 1
        expected = 37 if geo == "state" else 51
        msg = f"Annexure {ann:>4} ({geo}): {nrows} rows, {len(schema)} cols"
        if nrows != expected:
            msg += f"  <-- expected {expected} rows"
        print(msg)
        log.append(msg)
    os.makedirs(outdir, exist_ok=True)
    fields = list(out[0].keys())
    with open(os.path.join(outdir, f"annexures_long_{edition}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    with open(os.path.join(outdir, f"row_tokens_{edition}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rowtok[0].keys()))
        w.writeheader()
        w.writerows(rowtok)
    with open(os.path.join(outdir, f"extract_log_{edition}.txt"), "w") as f:
        f.write("\n".join(log))
    print(len(out), "values written")


if __name__ == "__main__":
    main(*sys.argv[1:4])
