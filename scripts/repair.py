"""Repair known printing defects in the source PDF, using the table's own totals as the constraint.

Defect seen in the 2024 edition, Annexure 30 (killed by age x sex), in small States/UTs: two
neighbouring cells are printed run together. For example, Chandigarh shows "73" in the 60+ Male
cell and leaves 45-60 Female blank; the true values are 7 and 3. Working from the row's raw token
sequence, we try every way of splitting merged numbers back into two cells. A repair is accepted
only if exactly one resulting set of values makes both the Male and Female sums equal the printed
Total columns. Every repair is logged.

Usage: python scripts/repair.py <in_long.csv> <row_tokens.csv> <out_long.csv> <repair_log.csv>
"""
import sys, itertools
import pandas as pd

BANDS = ["<18", "18-25", "25-35", "35-45", "45-60", "60+", "Age not known", "Total"]
CELLS = [(b, s) for b in BANDS for s in ["Male", "Female"]]   # print order, 16 cells


def split_options(tok):
    s = tok.replace(",", "")
    opts = set()
    for i in range(1, len(s)):
        opts.add((s[:i], s[i:]))
        opts.add((s[i:], s[:i]))   # some merged cells print the right-hand value first
    return list(opts)


def consistent(vals):
    v = dict(zip(CELLS, vals))
    return all(sum(v[(b, s)] for b in BANDS[:-1]) == v[("Total", s)] for s in ["Male", "Female"])


def fill_blanks(seq):
    """seq: list of str or None (a blank cell). Fill each sex's single blank by subtraction."""
    vals = [None if x is None else int(x.replace(",", "")) for x in seq]
    v = dict(zip(CELLS, vals))
    for s in ["Male", "Female"]:
        blanks = [b for b in BANDS[:-1] if v[(b, s)] is None]
        if len(blanks) > 1 or v[("Total", s)] is None:
            return None
        if blanks:
            rest = v[("Total", s)] - sum(v[(b, s)] for b in BANDS[:-1] if b != blanks[0])
            if rest < 0:
                return None
            v[(blanks[0], s)] = rest
    out = [v[c] for c in CELLS]
    return out if consistent(out) else None


def solve(tokens):
    """Rebuild the 16 cells from a short token row using (a) splitting merged numbers and
    (b) blank cells recovered by subtraction from the Total. Prefer the fewest blanks."""
    missing = len(CELLS) - len(tokens)
    if missing == 0:
        r = fill_blanks(tokens)
        return [r] if r else []
    splittable = [i for i, t in enumerate(tokens[:-2]) if len(t.replace(",", "")) >= 2]
    for n_blank in range(0, missing + 1):          # try pure splits first, then allow blanks
        n_split = missing - n_blank
        sols = set()
        for chosen in itertools.combinations(splittable, n_split):
            for parts in itertools.product(*[split_options(tokens[i]) for i in chosen]):
                pm = dict(zip(chosen, parts))
                base = []
                for i, t in enumerate(tokens):
                    base += list(pm[i]) if i in pm else [t]
                body = len(base) - 2                   # blanks can sit anywhere before the totals
                for pos in itertools.combinations(range(body + n_blank), n_blank):
                    seq, it = [], iter(base[:-2])
                    for k in range(body + n_blank):
                        seq.append(None if k in pos else next(it))
                    r = fill_blanks(seq + base[-2:])
                    if r:
                        sols.add(tuple(r))
        if sols:
            return [list(x) for x in sols]
    return []


def main(inp, tokp, out, logp, source="Annexure 30"):
    df = pd.read_csv(inp, keep_default_na=False, dtype={"raw": str}, low_memory=False)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["note"] = ""
    toks = pd.read_csv(tokp, keep_default_na=False, dtype=str)
    toks = toks[(toks.source == source) & (toks.geo != "TOTAL")]
    logs, ambiguous = [], []
    for r in toks.itertuples():
        seq = r.tokens.split()
        sub = df[(df.source == source) & (df.geo == r.geo)]
        cur = {(x.cat1, x.cat2): x.value for x in sub.itertuples()}
        if all(c in cur for c in CELLS) and consistent([int(cur[c]) for c in CELLS]):
            continue
        sols = solve(seq)
        if len(sols) > 1:
            ambiguous.append((r, sols))
            continue
        if len(sols) != 1:
            logs.append(dict(source=source, geo=r.geo, cell="", printed_row=r.tokens, repaired="",
                             status=f"NOT REPAIRED ({len(sols)} candidate solutions)"))
            continue
        sol = dict(zip(CELLS, sols[0]))
        df = df[~((df.source == source) & (df.geo == r.geo))]
        template = sub.iloc[0].to_dict()
        rows = []
        for (b, s), v in sol.items():
            row = dict(template, cat1=b, cat2=s, value=v, raw="",
                       note="repaired: merged cells in PDF split using row totals")
            if cur.get((b, s)) != v:
                logs.append(dict(source=source, geo=r.geo, cell=f"{b} {s}", printed_row=r.tokens,
                                 repaired=v, status="repaired"))
            rows.append(row)
        df = pd.concat([df, pd.DataFrame(rows)], ignore_index=True)
    # tie-break: the national Total row must equal the sum over States/UTs for every cell
    for r, sols in ambiguous:
        sub = df[(df.source == source)]
        nat = {(x.cat1, x.cat2): x.value for x in sub[sub.geo == "IN"].itertuples()}
        others = sub[(sub.geo != "IN") & (sub.geo != r.geo)].groupby(["cat1", "cat2"])["value"].sum()
        resid = [nat[c] - others.get(c, 0) for c in CELLS]
        match = [s_ for s_ in sols if all(abs(a - b) < 0.5 for a, b in zip(s_, resid))]
        if len(match) == 1:
            cur = {(x.cat1, x.cat2): x.value for x in sub[sub.geo == r.geo].itertuples()}
            template = sub[sub.geo == r.geo].iloc[0].to_dict()
            df = df[~((df.source == source) & (df.geo == r.geo))]
            rows = []
            for (b, s_), v in zip(CELLS, match[0]):
                rows.append(dict(template, cat1=b, cat2=s_, value=v, raw="",
                                 note="repaired: merged cells split using row and national column totals"))
                if cur.get((b, s_)) != v:
                    logs.append(dict(source=source, geo=r.geo, cell=f"{b} {s_}", printed_row=r.tokens,
                                     repaired=v, status="repaired (column-total tie-break)"))
            df = pd.concat([df, pd.DataFrame(rows)], ignore_index=True)
        else:
            logs.append(dict(source=source, geo=r.geo, cell="", printed_row=r.tokens, repaired="",
                             status=f"NOT REPAIRED ({len(sols)} candidates)"))
    df.to_csv(out, index=False)
    log = pd.DataFrame(logs)
    log.to_csv(logp, index=False)
    print(log[["geo", "cell", "repaired", "status"]].to_string() if len(log) else "nothing to repair")


if __name__ == "__main__":
    main(*sys.argv[1:5])
