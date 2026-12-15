"""Rate-source and publication-lag check for daily USD roll-ups of MXN, BRL, and CLP books.

For each date d this asks one question. If a group rolls a local entity's balance into USD
on day d, how far apart are the two rates it could reasonably pick?

  MXN  Tax rate under CFF art. 20 = the Banxico FIX published in the DOF on the last
       publication day BEFORE d (the FIX itself is set one banking day before it is
       published, so this rate is usually two banking days old) vs the Fed H.10 noon
       rate for d.
  BRL  PTAX venda for d (BCB, set around 13:00 Brasilia the same day) vs Fed H.10 noon
       rate for d.
  CLP  Dolar observado in force on d (built from the PRIOR banking day's trades) vs the
       observado in force the next banking day (built from d's own trades). No H.10
       series exists for CLP, so this isolates the one-day lag.

Gap in basis points = (rate_a / rate_b - 1) * 10,000. On a USD-equivalent balance B the
roll-up differs by about B * |gap| / 10,000.
"""
import bisect
import csv
import datetime as dt
import json
import pathlib
import re
import statistics

ROOT = pathlib.Path(__file__).parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "results"
START = dt.date(2024, 1, 1)
END = dt.date(2026, 11, 30)  # last complete month-end in the pull
BALANCE_USD = 10_000_000


# ---------- loaders ----------
def load_fred(col):
    out = {}
    with open(RAW / "fred_h10.csv") as f:
        for row in csv.DictReader(f):
            v = row[col].strip()
            if v and v != ".":
                out[dt.date.fromisoformat(row["observation_date"])] = float(v)
    return out


def load_dof():
    d = json.loads((RAW / "dof_fix_158.json").read_text())
    out = {}
    for r in d["ListaIndicadores"]:
        day, mon, yr = r["fecha"].split("-")
        out[dt.date(int(yr), int(mon), int(day))] = float(r["valor"])
    return out


def load_ptax():
    d = json.loads((RAW / "bcb_ptax.json").read_text())
    out = {}
    for r in d["value"]:
        out[dt.date.fromisoformat(r["dataHoraCotacao"][:10])] = float(r["cotacaoVenda"])
    return out


MONTHS = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
          "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}


def parse_sii(html, year):
    out = {}
    for name, block in re.findall(r"id='mes_(\w+)'>(.*?)</table>", html, re.S):
        if name not in MONTHS:  # skip the "all months" export table (comma decimals)
            continue
        m = MONTHS[name]
        for day, val in re.findall(r"<strong>(\d+)</strong></th>\s*<td[^>]*>([\d.,]*)</td>", block):
            if val:
                out[dt.date(year, m, int(day))] = float(val.replace(",", ""))
    return out


def load_sii():
    out = {}
    for p in sorted(RAW.glob("sii_dolar_*.htm")):
        year = int(p.stem.split("_")[-1])
        out.update(parse_sii(p.read_text(encoding="latin-1"), year))
    return out


# ---------- date rules ----------
def last_on_or_before(series_dates, d):
    i = bisect.bisect_right(series_dates, d)
    return series_dates[i - 1] if i else None


def last_strictly_before(series_dates, d):
    i = bisect.bisect_left(series_dates, d)
    return series_dates[i - 1] if i else None


def first_strictly_after(series_dates, d):
    i = bisect.bisect_right(series_dates, d)
    return series_dates[i] if i < len(series_dates) else None


def month_ends(start, end):
    out, y, m = [], start.year, start.month
    while True:
        nxt = dt.date(y + (m == 12), m % 12 + 1, 1)
        me = nxt - dt.timedelta(days=1)
        if me > end:
            return out
        out.append(me)
        y, m = nxt.year, nxt.month


def gap_bps(a, b):
    return (a / b - 1.0) * 10_000


# ---------- pairings ----------
def pair_mxn(d, dof, dof_dates, h10, h10_dates):
    pub = last_strictly_before(dof_dates, d)
    ref = last_on_or_before(h10_dates, d)
    if pub is None or ref is None:
        return None
    return {"rate_a": dof[pub], "date_a": pub, "rate_b": h10[ref], "date_b": ref}


def pair_mxn_fix_same_day(d, dof, dof_dates, h10, h10_dates):
    """Decomposition helper: the FIX SET on the last banking day <= d is the one the DOF
    prints on the next publication day. Compare it with H.10 (source effect only)."""
    ref = last_on_or_before(h10_dates, d)
    if ref is None:
        return None
    if ref not in dof:  # no DOF issue that day = Mexican bank holiday, so no FIX was set
        ref = last_strictly_before([x for x in h10_dates if x in dof], ref)
        if ref is None:
            return None
    pub = first_strictly_after(dof_dates, ref)
    if pub is None:
        return None
    return {"rate_a": dof[pub], "date_a": pub, "rate_b": h10[ref], "date_b": ref}


def pair_brl(d, ptax, ptax_dates, h10, h10_dates):
    a = last_on_or_before(ptax_dates, d)
    b = last_on_or_before(h10_dates, d)
    if a is None or b is None:
        return None
    return {"rate_a": ptax[a], "date_a": a, "rate_b": h10[b], "date_b": b}


def pair_clp(d, obs, obs_dates):
    a = last_on_or_before(obs_dates, d)
    b = first_strictly_after(obs_dates, d)
    if a is None or b is None:
        return None
    return {"rate_a": obs[a], "date_a": a, "rate_b": obs[b], "date_b": b}


def summarize(gaps):
    ab = sorted(abs(g["gap_bps"]) for g in gaps)
    worst = max(gaps, key=lambda g: abs(g["gap_bps"]))
    p95 = ab[min(len(ab) - 1, int(round(0.95 * (len(ab) - 1))))]
    return {
        "n": len(ab),
        "mean_abs_bps": round(statistics.fmean(ab), 1),
        "median_abs_bps": round(statistics.median(ab), 1),
        "p95_abs_bps": round(p95, 1),
        "max_abs_bps": round(ab[-1], 1),
        "max_date": worst["date"],
        "share_over_50bps": round(sum(x > 50 for x in ab) / len(ab), 3),
        "usd_per_10m_mean": round(BALANCE_USD * statistics.fmean(ab) / 10_000),
        "usd_per_10m_max": round(BALANCE_USD * ab[-1] / 10_000),
    }


def run():
    h10_mx, h10_br = load_fred("DEXMXUS"), load_fred("DEXBZUS")
    dof, ptax, obs = load_dof(), load_ptax(), load_sii()
    s = {k: sorted(v) for k, v in
         {"h10_mx": h10_mx, "h10_br": h10_br, "dof": dof, "ptax": ptax, "obs": obs}.items()}

    def build(dates):
        rows = {"MXN": [], "MXN_source_only": [], "BRL": [], "CLP": []}
        for d in dates:
            for ccy, p in (("MXN", pair_mxn(d, dof, s["dof"], h10_mx, s["h10_mx"])),
                           ("MXN_source_only", pair_mxn_fix_same_day(d, dof, s["dof"], h10_mx, s["h10_mx"])),
                           ("BRL", pair_brl(d, ptax, s["ptax"], h10_br, s["h10_br"])),
                           ("CLP", pair_clp(d, obs, s["obs"]))):
                if p:
                    rows[ccy].append({"ccy": ccy, "date": d.isoformat(),
                                      "rate_a": p["rate_a"], "date_a": p["date_a"].isoformat(),
                                      "rate_b": p["rate_b"], "date_b": p["date_b"].isoformat(),
                                      "gap_bps": round(gap_bps(p["rate_a"], p["rate_b"]), 2)})
        return rows

    mes = month_ends(START, END)
    # daily sample: every date where the reference series has its own print
    daily_dates = {"MXN": [d for d in s["h10_mx"] if START <= d <= END],
                   "MXN_source_only": [d for d in s["h10_mx"] if START <= d <= END and d in dof],
                   "BRL": [d for d in s["h10_br"] if START <= d <= END],
                   "CLP": [d for d in s["obs"] if START <= d <= END]}
    me_rows = build(mes)
    daily_rows = {}
    for ccy, ds in daily_dates.items():
        daily_rows[ccy] = build(ds)[ccy]

    OUT.mkdir(exist_ok=True)
    fields = ["ccy", "date", "rate_a", "date_a", "rate_b", "date_b", "gap_bps"]
    for name, rows in (("month_end_gaps.csv", me_rows), ("daily_gaps.csv", daily_rows)):
        with open(OUT / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for ccy in ("MXN", "MXN_source_only", "BRL", "CLP"):
                w.writerows(rows[ccy])

    summary = {
        "window": [START.isoformat(), END.isoformat()],
        "month_ends": len(mes),
        "balance_usd": BALANCE_USD,
        "month_end": {c: summarize(me_rows[c]) for c in me_rows},
        "daily": {c: summarize(daily_rows[c]) for c in daily_rows},
        "lag_days_mxn_month_end_mean": round(statistics.fmean(
            (dt.date.fromisoformat(r["date"]) - dt.date.fromisoformat(r["date_a"])).days
            for r in me_rows["MXN"]), 2),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
