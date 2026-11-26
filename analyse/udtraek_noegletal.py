"""Omdanner Ørsteds nøgletalsark (factsheet financial data) til en lang tabel.

Hver række er ét nøgletal for én periode. Årstal hedder fx "FY2025" og kvartaler "Q2 2026".
Arket fra Q3 2026 ligger efter data cut-off og bruges kun i diskussionen.

Kør: uv run analyse/udtraek_noegletal.py
"""

import re

import pandas as pd

from faelles import BEHANDLET, RAA

ARK = ["noegletal_2026_q2", "noegletal_2026_q3"]
PERIODE = re.compile(r"^(FY|Q[1-4])\s*(\d{4})")


def periode(celle) -> str | None:
    tekst = str(celle).replace("\n", " ").strip()
    if (m := PERIODE.match(tekst)) is None:
        tekst = tekst.replace("\n", " ")
        m = re.match(r"^\d{1,2} \w+ (\d{4})$", tekst)
        return tekst if m else None
    return f"FY{m.group(2)}" if m.group(1) == "FY" else f"{m.group(1)} {m.group(2)}"


def ark_til_lang(df: pd.DataFrame, ark: str) -> pd.DataFrame:
    rækker = []
    perioder: dict[int, str] = {}
    for _, række in df.iterrows():
        fundne = {j: p for j, c in række.items() if (p := periode(c))}
        if len(fundne) >= 4:
            perioder = fundne
            continue
        etiket = next((str(c).strip() for c in række.iloc[:3] if isinstance(c, str)), None)
        if not perioder or etiket is None:
            continue
        for j, p in perioder.items():
            værdi = pd.to_numeric(række.get(j), errors="coerce")
            if pd.notna(værdi):
                rækker.append({"ark": ark, "noegletal": etiket, "periode": p, "vaerdi": værdi})
    return pd.DataFrame(rækker)


def main() -> None:
    samlet = []
    for navn in ARK:
        for ark, df in pd.read_excel(RAA / "dokumenter" / f"{navn}.xlsx", sheet_name=None, header=None).items():
            lang = ark_til_lang(df, ark)
            if not lang.empty:
                samlet.append(lang.assign(kilde=navn))
    df = pd.concat(samlet)
    # Nyeste ark vinder, hvis samme tal står i begge.
    df = df.drop_duplicates(["ark", "noegletal", "periode"], keep="last")
    sti = BEHANDLET / "orsted_noegletal.csv"
    sti.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(sti, index=False)
    print(f"Gemt {sti.name} ({len(df)} rækker)")


if __name__ == "__main__":
    main()
