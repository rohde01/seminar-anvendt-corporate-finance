"""Henter aktiekurser, udbytter, indeks og valutakurser til betaestimationen.

Kilder:
- Nasdaq Nordic: Ørsted og OMX Copenhagen GI. API'et har kun data fra 28. november 2016.
- Yahoo Finance: Ørsted før 28. november 2016, Ørsteds udbytter og peers.
- MSCI: MSCI Europe i EUR, gross og net return.
- ECB: dagligt fixede valutakurser.

Kør: uv run analyse/hent_kurser.py
"""

import pandas as pd
import yfinance as yf

from faelles import CUTOFF, RAA, START, gem, hent

NASDAQ = {
    "orsted": ("TX2085844", "SHARES"),
    "omxcgi": ("IX658", "INDEXES"),
}

PEERS = {
    "orsted": "ORSTED.CO",
    "rwe": "RWE.DE",
    "edpr": "EDPR.LS",
    "iberdrola": "IBE.MC",
    "sse": "SSE.L",
}

# MSCI's indekskode for MSCI Europe er 990500.
MSCI = {"msci_europe": "990500"}

VALUTA = ["DKK", "GBP"]


def tal(serie: pd.Series) -> pd.Series:
    return pd.to_numeric(serie.str.replace(",", ""), errors="coerce")


def nasdaq(orderbook: str, klasse: str) -> pd.DataFrame:
    url = f"https://api.nasdaq.com/api/nordic/instruments/{orderbook}/chart/download"
    data = hent(url, params={"assetClass": klasse, "fromDate": START, "toDate": CUTOFF}).json()
    df = pd.DataFrame(data["data"]["charts"]["rows"])
    df["dato"] = pd.to_datetime(df.pop("dateTime"))
    df = df.set_index("dato").sort_index()
    kolonner = {"close": "luk", "totalVolume": "volumen", "turnover": "omsaetning"}
    return df[list(kolonner)].replace("", None).apply(lambda s: tal(s.astype(str))).rename(columns=kolonner)


def yahoo(ticker: str) -> pd.DataFrame:
    df = yf.Ticker(ticker).history(start=START, end="2026-10-01", auto_adjust=False, actions=True)
    df.index = pd.DatetimeIndex(df.index.date, name="dato")
    kolonner = {"Close": "luk", "Adj Close": "luk_justeret", "Dividends": "udbytte", "Stock Splits": "split", "Volume": "volumen"}
    return df[list(kolonner)].rename(columns=kolonner)


def msci(kode: str, variant: str) -> pd.Series:
    url = "https://app2.msci.com/products/service/index/indexmaster/getLevelDataForGraph"
    params = {
        "currency_symbol": "EUR",
        "index_variant": variant,
        "start_date": START.replace("-", ""),
        "end_date": CUTOFF.replace("-", ""),
        "data_frequency": "DAILY",
        "index_codes": kode,
    }
    niveauer = hent(url, params=params).json()["indexes"]["INDEX_LEVELS"]
    df = pd.DataFrame(niveauer)
    df["dato"] = pd.to_datetime(df["calc_date"].astype(str))
    return df.set_index("dato")["level_eod"].rename(variant.lower())


def ecb_valuta(valuta: str) -> pd.Series:
    url = f"https://data-api.ecb.europa.eu/service/data/EXR/D.{valuta}.EUR.SP00.A"
    df = pd.read_csv(
        pd.io.common.StringIO(hent(url, params={"startPeriod": START, "endPeriod": CUTOFF, "format": "csvdata"}).text)
    )
    df["dato"] = pd.to_datetime(df["TIME_PERIOD"])
    return df.set_index("dato")["OBS_VALUE"].rename(valuta)


def main() -> None:
    for navn, (orderbook, klasse) in NASDAQ.items():
        gem(nasdaq(orderbook, klasse), RAA / "kurser" / f"nasdaq_{navn}.csv")

    for navn, ticker in PEERS.items():
        gem(yahoo(ticker), RAA / "kurser" / f"yahoo_{navn}.csv")

    for navn, kode in MSCI.items():
        df = pd.concat([msci(kode, "GRTR"), msci(kode, "NETR")], axis=1)
        gem(df, RAA / "kurser" / f"{navn}_eur.csv")

    df = pd.concat([ecb_valuta(v) for v in VALUTA], axis=1)
    df.columns = [f"{v}_per_EUR" for v in VALUTA]
    gem(df, RAA / "kurser" / "ecb_valutakurser.csv")


if __name__ == "__main__":
    main()
