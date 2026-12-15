import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import fxcheck as fx  # noqa: E402

D = dt.date


def test_gap_bps():
    assert round(fx.gap_bps(20.2, 20.0), 6) == 100.0
    assert fx.gap_bps(10, 10) == 0


def test_date_rules():
    ds = [D(2024, 12, 27), D(2024, 12, 30), D(2024, 12, 31), D(2025, 1, 2)]
    assert fx.last_on_or_before(ds, D(2024, 12, 31)) == D(2024, 12, 31)
    assert fx.last_strictly_before(ds, D(2024, 12, 31)) == D(2024, 12, 30)
    assert fx.first_strictly_after(ds, D(2024, 12, 31)) == D(2025, 1, 2)
    assert fx.last_on_or_before(ds, D(2024, 1, 1)) is None


def test_month_ends():
    me = fx.month_ends(D(2024, 1, 1), D(2024, 3, 31))
    assert me == [D(2024, 1, 31), D(2024, 2, 29), D(2024, 3, 31)]


def test_mxn_uses_dof_from_day_before():
    # CFF art. 20: the rate published in the DOF the day BEFORE, never the same day
    dof = {D(2024, 12, 30): 20.2683, D(2024, 12, 31): 20.5103}
    h10 = {D(2024, 12, 31): 20.8557}
    p = fx.pair_mxn(D(2024, 12, 31), dof, sorted(dof), h10, sorted(h10))
    assert p["date_a"] == D(2024, 12, 30) and p["rate_a"] == 20.2683


def test_mxn_weekend_month_end_falls_back():
    dof = {D(2024, 3, 27): 16.678, D(2024, 4, 1): 16.5}
    h10 = {D(2024, 3, 29): 16.5574}
    p = fx.pair_mxn(D(2024, 3, 31), dof, sorted(dof), h10, sorted(h10))
    assert p["date_a"] == D(2024, 3, 27) and p["date_b"] == D(2024, 3, 29)


def test_clp_pairs_in_force_vs_next():
    obs = {D(2024, 1, 31): 932.66, D(2024, 2, 1): 932.26}
    p = fx.pair_clp(D(2024, 1, 31), obs, sorted(obs))
    assert (p["rate_a"], p["rate_b"]) == (932.66, 932.26)


def test_parse_sii_skips_all_table():
    html = ("<div class='meses' id='mes_enero'><table><tr><th><strong>2</strong></th>"
            "<td width='200'>1000.76</td><th><strong>3</strong></th><td width='200'></td></tr></table>"
            "<div class='meses' id='mes_all'><table><tr><th>1</th><td>953,07</td></tr></table>")
    assert fx.parse_sii(html, 2025) == {D(2025, 1, 2): 1000.76}


def test_raw_data_loads_and_covers_window():
    for series in (fx.load_dof(), fx.load_ptax(), fx.load_sii(), fx.load_fred("DEXMXUS")):
        assert min(series) <= D(2024, 1, 3) and max(series) >= D(2026, 11, 30)
        assert all(v > 0 for v in series.values())


def test_results_reproduce():
    saved = json.loads((ROOT / "results" / "summary.json").read_text())
    assert fx.run() == saved
