"""Bygger totalafkastindeks og ugentlige og månedlige afkast til betaestimationen.

Ørsted:
- Nasdaq Nordics kurser er korrigeret for fortegningsemissionen med faktoren FAKTOR_NASDAQ.
  Første handelsdag uden tegningsret var 17. september 2025 ifølge emissionsprospektet. Yahoos rå
  kurser har springet fejlagtigt 8. september 2025, så de bruges ikke efter november 2016.
  Faktoren svarer til TERP ved 15 nye aktier for hver 7 til 66,60 kr., se tjek_faktor().
- Kurser før 28. november 2016 kommer fra Yahoo og omregnes til Nasdaqs skala.
- Udbytter lægges til på ex-dagen. Yahoos udbytter er allerede divideret med Nasdaqs faktor.

Peers bruger Yahoos udbyttejusterede kurser. Alle serier omregnes også til EUR med ECB's kurser.
Risikofri rente er 3-måneders spotrenten fra ECB's AAA-kurve.

Kør: uv run analyse/byg_afkast.py
"""

import numpy as np
import pandas as pd

from faelles import BEHANDLET, RAA, gem

KURSER = RAA / "kurser"

FAKTOR_NASDAQ = 1.79922  # Yahoos rå kurs før 8. september 2025 delt med Nasdaqs justerede kurs.
SIDSTE_CUM_DAG = pd.Timestamp("2025-09-16")
TEGNINGSKURS, NYE, GAMLE = 66.60, 15, 7

PEERS = {"rwe": "EUR", "edpr": "EUR", "iberdrola": "EUR", "sse": "GBP"}


def læs(navn: str) -> pd.DataFrame:
    return pd.read_csv(KURSER / f"{navn}.csv", index_col=0, parse_dates=True)


def tjek_faktor(nasdaq: pd.Series) -> None:
    """Viser at Nasdaqs faktor er lig kurs med tegningsret delt med TERP."""
    kurs_cum = nasdaq[SIDSTE_CUM_DAG] * FAKTOR_NASDAQ
    terp = (GAMLE * kurs_cum + NYE * TEGNINGSKURS) / (GAMLE + NYE)
    print(f"Kurs 16. september 2025 {kurs_cum:.2f} kr., TERP {terp:.2f} kr., faktor {kurs_cum / terp:.5f}")


def orsted_totalafkast() -> pd.Series:
    nasdaq = læs("nasdaq_orsted")["luk"]
    yahoo = læs("yahoo_orsted")
    tidlig = yahoo.loc[yahoo.index < nasdaq.index[0], "luk"] / FAKTOR_NASDAQ
    kurs = pd.concat([tidlig, nasdaq]).sort_index()

    udbytte = yahoo["udbytte"].reindex(kurs.index).fillna(0.0)
    brutto = (kurs + udbytte) / kurs.shift(1)
    tjek_faktor(nasdaq)
    return brutto.fillna(1.0).cumprod().rename("orsted")


def main() -> None:
    valuta = læs("ecb_valutakurser")
    aaa = pd.read_csv(RAA / "renter" / "ecb_aaa_spotrenter.csv", index_col=0, parse_dates=True)

    lokal = {
        "orsted": orsted_totalafkast(),
        "omxcgi": læs("nasdaq_omxcgi")["luk"],
        "msci_europe_gr": læs("msci_europe_eur")["grtr"],
        "msci_europe_nr": læs("msci_europe_eur")["netr"],
    }
    lokal |= {navn: læs(f"yahoo_{navn}")["luk_justeret"] for navn in PEERS}

    valuta_for = {"orsted": "DKK", "omxcgi": "DKK"} | PEERS
    eur = {}
    for navn, serie in lokal.items():
        kode = valuta_for.get(navn, "EUR")
        if kode == "EUR":
            eur[navn] = serie
        else:
            kurs = valuta[f"{kode}_per_EUR"].reindex(serie.index).ffill()
            eur[navn] = serie / kurs

    niveau_lokal = pd.DataFrame(lokal).sort_index()
    niveau_eur = pd.DataFrame(eur).sort_index()
    gem(niveau_lokal, BEHANDLET / "totalafkastindeks_lokal_valuta.csv")
    gem(niveau_eur, BEHANDLET / "totalafkastindeks_eur.csv")

    rf_kont = aaa["3M"].reindex(niveau_eur.index).ffill() / 100
    for navn, frekvens, år in [("ugentlig", "W-WED", 52), ("maanedlig", "ME", 12)]:
        for valutanavn, niveau in [("eur", niveau_eur), ("lokal_valuta", niveau_lokal)]:
            # Sidste kendte kurs i perioden. Perioder uden handel giver NaN frem for 0-afkast.
            periodiseret = niveau.resample(frekvens).last()
            afkast = periodiseret.pct_change(fill_method=None).iloc[1:]
            rf = rf_kont.resample(frekvens).last().shift(1).reindex(afkast.index)
            afkast["rf"] = np.expm1(rf / år)
            gem(afkast, BEHANDLET / f"afkast_{navn}_{valutanavn}.csv")


if __name__ == "__main__":
    main()
