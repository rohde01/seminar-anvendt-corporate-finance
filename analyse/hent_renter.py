"""Henter risikofri renter i EUR.

Kilder:
- ECB: AAA-statsrentekurven (Svensson, nulkuponrenter, kontinuerlig forrentning) og €STR.
- Bundesbank: tyske nulkuponrenter (Svensson) som kontrol af AAA-kurven.

EUR-swaprenter findes ikke som frie data og skal hentes fra Bloomberg (se data/bloomberg.md).

Kør: uv run analyse/hent_renter.py
"""

from io import StringIO

import pandas as pd

from faelles import CUTOFF, RAA, START, gem, hent

LOEBETIDER = ["3M", "6M", "1Y", "2Y", "3Y", "4Y", "5Y", "7Y", "10Y", "15Y", "20Y", "30Y"]
BUND = ["01", "02", "05", "10", "20", "30"]


def ecb(noegle: str) -> pd.Series:
    datasaet, serie = noegle.split("/", 1)
    url = f"https://data-api.ecb.europa.eu/service/data/{datasaet}/{serie}"
    tekst = hent(url, params={"startPeriod": START, "endPeriod": CUTOFF, "format": "csvdata"}).text
    df = pd.read_csv(StringIO(tekst))
    df["dato"] = pd.to_datetime(df["TIME_PERIOD"])
    return df.set_index("dato")["OBS_VALUE"]


def bundesbank(loebetid: str) -> pd.Series:
    serie = f"D.I.ZST.ZI.EUR.S1311.B.A604.R{loebetid}XX.R.A.A._Z._Z.A"
    url = f"https://api.statistiken.bundesbank.de/rest/data/BBSIS/{serie}"
    tekst = hent(url, params={"startPeriod": START, "endPeriod": CUTOFF}, headers={"Accept": "text/csv"}).text
    df = pd.read_csv(StringIO(tekst), sep=";")
    df["dato"] = pd.to_datetime(df["TIME_PERIOD"])
    return pd.to_numeric(df.set_index("dato")["OBS_VALUE"], errors="coerce")


def main() -> None:
    aaa = pd.concat(
        {l: ecb(f"YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{l}") for l in LOEBETIDER}, axis=1
    )
    gem(aaa, RAA / "renter" / "ecb_aaa_spotrenter.csv")

    gem(ecb("EST/B.EU000A2X2A25.WT").rename("estr").to_frame(), RAA / "renter" / "ecb_estr.csv")

    bund = pd.concat({f"{int(l)}Y": bundesbank(l) for l in BUND}, axis=1).dropna(how="all")
    gem(bund, RAA / "renter" / "bundesbank_nulkuponrenter.csv")


if __name__ == "__main__":
    main()
