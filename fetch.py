"""Download the four public FX series this check uses into data/raw/.

Sources (all public, no key, no login):
  BRL  Banco Central do Brasil PTAX (olinda.bcb.gov.br open data API)
  MXN  Banxico FIX as published in the Diario Oficial de la Federacion (sidof.segob.gob.mx, indicator 158)
  CLP  Dolar observado as listed by Chile's tax authority SII (sii.cl yearly tables)
  US   Federal Reserve H.10 noon buying rates via FRED (DEXMXUS, DEXBZUS)
"""
import json
import pathlib
import subprocess

RAW = pathlib.Path(__file__).parent / "data" / "raw"
START, END = "2024-01-01", "2026-12-11"


def get(url):
    # curl uses the system certificate store, which python.org builds on macOS lack by default
    return subprocess.run(["curl", "-sSfL", "--max-time", "90", url],
                          check=True, capture_output=True).stdout


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    y0, m0, d0 = START.split("-")
    y1, m1, d1 = END.split("-")
    ptax = ("https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
            "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
            f"?@dataInicial='{m0}-{d0}-{y0}'&@dataFinalCotacao='{m1}-{d1}-{y1}'&$format=json")
    (RAW / "bcb_ptax.json").write_bytes(get(ptax))
    dof = f"https://sidofqa.segob.gob.mx/dof/sidof/indicadores/158/{d0}-{m0}-{y0}/{d1}-{m1}-{y1}"
    (RAW / "dof_fix_158.json").write_bytes(get(dof))
    for y in range(int(y0), int(y1) + 1):
        (RAW / f"sii_dolar_{y}.htm").write_bytes(get(f"https://www.sii.cl/valores_y_fechas/dolar/dolar{y}.htm"))
    fred = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXMXUS,DEXBZUS"  # full history; analysis filters dates
    (RAW / "fred_h10.csv").write_bytes(get(fred))
    print("saved:", sorted(p.name for p in RAW.iterdir()))


if __name__ == "__main__":
    main()
