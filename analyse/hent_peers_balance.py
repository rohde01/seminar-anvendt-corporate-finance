"""Henter peers' balancer og aktieantal fra Yahoo Finance til at fjerne gearingen fra betaerne.

Yahoo dækker kun de seneste fire til fem regnskabsår og et par kvartaler. Tallene er et
udgangspunkt og skal stemmes af mod årsrapporterne for de år, betaestimationen dækker.

Kør: uv run analyse/hent_peers_balance.py
"""

import pandas as pd
import yfinance as yf

from faelles import RAA

PEERS = {"orsted": "ORSTED.CO", "rwe": "RWE.DE", "edpr": "EDPR.LS", "iberdrola": "IBE.MC", "sse": "SSE.L"}
POSTER = [
    "Total Debt",
    "Net Debt",
    "Cash And Cash Equivalents",
    "Cash Cash Equivalents And Short Term Investments",
    "Stockholders Equity",
    "Minority Interest",
    "Ordinary Shares Number",
    "Share Issued",
]


def main() -> None:
    rækker = []
    for navn, ticker in PEERS.items():
        t = yf.Ticker(ticker)
        valuta = t.info.get("financialCurrency")
        for frekvens, balance in [("aar", t.balance_sheet), ("kvartal", t.quarterly_balance_sheet)]:
            for post in POSTER:
                if post not in balance.index:
                    continue
                for dato, værdi in balance.loc[post].dropna().items():
                    rækker.append(
                        {"selskab": navn, "frekvens": frekvens, "dato": dato.date(), "post": post,
                         "vaerdi": værdi, "valuta": valuta}
                    )
    df = pd.DataFrame(rækker).sort_values(["selskab", "frekvens", "post", "dato"])
    sti = RAA / "peers" / "yahoo_balancer.csv"
    sti.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(sti, index=False)
    print(f"Gemt {sti.name} ({len(df)} rækker)")
    print(df.groupby(["selskab", "frekvens"])["dato"].agg(["min", "max"]))


if __name__ == "__main__":
    main()
