"""Fail if any headline number in README.md does not match results/summary.json."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parent
s = json.loads((ROOT / "results" / "summary.json").read_text())
readme = (ROOT / "README.md").read_text()

me, dl = s["month_end"], s["daily"]
expected = {
    "month-end count": f"{s['month_ends']} month-ends",
    "MXN month-end mean": f"{me['MXN']['mean_abs_bps']} bps",
    "MXN month-end median": f"{me['MXN']['median_abs_bps']} bps",
    "MXN month-end max": f"{me['MXN']['max_abs_bps']} bps",
    "MXN month-end max date": me["MXN"]["max_date"],
    "MXN month-end max USD": f"${me['MXN']['usd_per_10m_max']:,}",
    "MXN month-end mean USD": f"${me['MXN']['usd_per_10m_mean']:,}",
    "MXN month-end share>50": f"{round(me['MXN']['share_over_50bps'] * me['MXN']['n'])} of {me['MXN']['n']}",
    "MXN source-only month-end mean": f"{me['MXN_source_only']['mean_abs_bps']} bps",
    "MXN daily mean": f"{dl['MXN']['mean_abs_bps']} bps",
    "MXN daily max": f"{dl['MXN']['max_abs_bps']} bps",
    "MXN daily max date": dl["MXN"]["max_date"],
    "MXN source-only daily mean": f"{dl['MXN_source_only']['mean_abs_bps']} bps",
    "BRL month-end mean": f"{me['BRL']['mean_abs_bps']} bps",
    "BRL month-end max": f"{me['BRL']['max_abs_bps']} bps",
    "BRL daily mean": f"{dl['BRL']['mean_abs_bps']} bps",
    "CLP month-end mean": f"{me['CLP']['mean_abs_bps']} bps",
    "CLP month-end max": f"{me['CLP']['max_abs_bps']} bps",
    "CLP month-end max date": me["CLP"]["max_date"],
    "CLP month-end mean USD": f"${me['CLP']['usd_per_10m_mean']:,}",
    "CLP daily mean": f"{dl['CLP']['mean_abs_bps']} bps",
    "CLP daily max": f"{dl['CLP']['max_abs_bps']} bps",
    "MXN lag days": f"{s['lag_days_mxn_month_end_mean']} calendar days",
}
missing = {k: v for k, v in expected.items() if v not in readme}
for k, v in expected.items():
    print(f"{'OK  ' if k not in missing else 'MISS'} {k}: {v}")
if missing:
    print(f"FAIL: {len(missing)} README numbers do not match results/summary.json")
    sys.exit(1)
print(f"PASS: all {len(expected)} README headline numbers match results/summary.json")
