# fx-rollup-rate-check

How much does the choice of daily FX rate move a USD roll-up of Mexican, Brazilian, and Chilean books? This repo pulls the official rates from public government sources and measures it, day by day and at every month-end from January 2024 to November 2026.

## Why this, and who it is for

[Sintropix](https://sintropix.com/) (YC Fall 2026, San Francisco) is an AI-native ERP that closes the books and files taxes for companies with entities in the US, Mexico, Brazil, and Chile ([YC profile](https://www.ycombinator.com/companies/sintropix)). Its site says "balances roll up into USD at daily FX rates" and lists local filings such as SAT monthly VAT (Mexico), DCTFWeb (Brazil), and SII Form 29 (Chile).

A group like that has two jobs for one balance on one day.

1. The local books and local tax filings have to use the statutory local rate.
2. The USD group number wants a rate for that day.

Those are often not the same rate, and in two of the three countries the statutory rate is a day or two old by design. This repo puts a number on the difference so a product can decide which rate goes where.

## The rate rules being tested

| Currency | Rate A (statutory / local) | Rate B (comparison) | What the gap isolates |
|---|---|---|---|
| MXN | Banxico FIX published in the Diario Oficial (DOF) on the last publication day **before** the date, per [CFF art. 20](https://leyes-mx.com/codigo_fiscal_de_la_federacion/20.htm). The FIX is set one banking day before the DOF prints it. | Fed H.10 noon buying rate for the date ([FRED DEXMXUS](https://fred.stlouisfed.org/series/DEXMXUS)) | publication lag plus rate source |
| MXN (source only) | FIX set on the date itself (printed in the next DOF issue) | Fed H.10 for the date | rate source alone, no lag |
| BRL | BCB PTAX venda for the date (BCB open data API, `olinda.bcb.gov.br`) | Fed H.10 for the date ([FRED DEXBZUS](https://fred.stlouisfed.org/series/DEXBZUS)) | rate source (both are same-day rates) |
| CLP | Dolar observado in force on the date, which is built from the **prior** banking day's trades ([BCCh methodology](https://si3.bcentral.cl/estadisticas/Principal1/Metodologias/EC/PARIDADES/Dolar_observado.pdf), [SII table](https://www.sii.cl/valores_y_fechas/dolar/dolar2025.htm)) | Dolar observado in force on the next banking day, which is built from the date's own trades | one-day lag alone (H.10 has no CLP series) |

Gap in basis points = (rate A / rate B - 1) x 10,000. On a balance worth $10,000,000, the USD roll-up moves by about $1,000 per basis point. Weekend and holiday month-ends use the last rate on or before the date.

## Results

Window is 2024-01-31 through 2026-11-30, which is 35 month-ends. Full rows are in `results/month_end_gaps.csv` and `results/daily_gaps.csv`, and the summary is `results/summary.json`.

**Mexico is where the rule matters most.** At month-ends, the CFF art. 20 rate differed from the same-day H.10 rate by 45.6 bps on average (median 31.1 bps), and by more than 50 bps at 12 of 35 month-ends. The worst was 281.6 bps on 2024-12-31, when the rate the tax rule points to was the FIX set on 2024-12-27 and the peso had weakened from about 20.27 to 20.86 per dollar by the 31st. On a $10M balance that is $281,650 of difference from the rate choice alone (average $45,569 per month-end). The tax rate was on average 1.49 calendar days older than the month-end date.

**Most of the Mexico gap is the lag, not the source.** Comparing the FIX set on the same day with H.10 drops the month-end gap to 7.2 bps on average, so the gap with the day-before rule is about six times the gap from the Banxico vs Fed source difference alone. Across every trading day the gap is 65.9 bps with the lag and 8.2 bps without it. The largest single-day gap was 473.0 bps on 2024-06-10, the week after Mexico's June 2024 election.

**Chile's one-day lag is almost as big.** The observado in force on a month-end differed from the next day's observado (the one built from that month-end's own trades) by 43.5 bps on average, up to 135.6 bps on 2024-07-31, or $43,481 per month-end on a $10M balance. Across all days the average was 54.3 bps with a max of 305.0 bps.

**Brazil is the smallest.** PTAX and H.10 are both same-day rates, and they differed by 20.7 bps on average at month-ends (max 96.6 bps) and 18.9 bps across all days.

### What this means for a daily USD roll-up

- Keep two rate tables per entity, the statutory one for local books and tax, and a same-day one for the group USD view, and record which one each number used. Using the Mexican tax rate for the USD consolidation would have been off by more than 50 bps at about a third of month-ends in this window.
- Month-end is the date that matters. The biggest Mexican gap in the sample landed on a fiscal year-end (2024-12-31).
- The lag is predictable, so it can be flagged before close. A large move between the statutory rate's fixing date and the balance date is the signal.

## How to run

```bash
python3 fetch.py          # downloads the raw files into data/raw/ (already included)
python3 fxcheck.py        # writes results/*.csv and results/summary.json
python3 -m pytest -q tests
python3 check_readme.py   # fails if any number above differs from results/summary.json
```

Python 3.10+ standard library only, plus pytest for the tests. `fetch.py` shells out to `curl`.

## Data sources

All public, no key, no login. The raw responses are saved in `data/raw/` so the run is reproducible.

- MXN FIX as printed in the DOF, indicator 158, from the DOF's public indicator service (`sidofqa.segob.gob.mx`). Mexican government publication.
- BRL PTAX from the Banco Central do Brasil open data OData API (`olinda.bcb.gov.br`). Open data.
- CLP dolar observado from the yearly tables of Chile's tax authority SII (`sii.cl`), which republishes the Banco Central de Chile series. Government publication.
- USD/MXN and USD/BRL noon buying rates from the Federal Reserve H.10 release via FRED. US government data.

## Limits

- H.10 is a noon New York buying rate, not a closing rate. It stands in for "a same-day market rate", which is what a group closing rate is meant to be. A true 4 PM London close would differ somewhat.
- The CLP comparison uses the next day's observado as the same-day rate because there is no free same-day CLP series without a key. It measures the lag only, not a source difference.
- CFF art. 20 also allows the rate at which the currency was actually bought, which this does not model. It covers the default rule only.
- This measures rate gaps, not any company's actual books. It says nothing about how Sintropix or any user sets up its rates.
- Holiday calendars differ by country. The code uses each series' own publication dates and skips Mexican bank holidays in the source-only comparison.
