"""Henter Ørsteds regnskaber, nøgletalsark, prospekter og obligationsvilkår.

Listen over dokumenter står i data/kilder_orsted.csv. Filer, der allerede findes, hentes ikke igen.
PDF'erne versioneres ikke i git, men kan altid hentes igen med dette script.

Kør: uv run analyse/hent_dokumenter.py
"""

import csv
import subprocess

from faelles import RAA, ROD, hent

MAPPE = RAA / "dokumenter"


def main() -> None:
    MAPPE.mkdir(parents=True, exist_ok=True)
    fejl = []
    with open(ROD / "data" / "kilder_orsted.csv", newline="") as f:
        for raekke in csv.DictReader(f):
            fil = MAPPE / raekke["fil"]
            if fil.exists():
                continue
            try:
                svar = hent(raekke["url"])
            except Exception as e:  # noqa: BLE001
                fejl.append(f"{fil.name}: {e}")
                continue
            fil.write_bytes(svar.content)
            print(f"Hentet {fil.name} ({len(svar.content) / 1e6:.1f} MB)")
    for linje in fejl:
        print("FEJL", linje)
    udtraek_tekst()


def udtraek_tekst() -> None:
    """Gemmer PDF'ernes tekst med pdftotext fra Poppler, så de kan gennemsøges med grep."""
    tekstmappe = MAPPE / "tekst"
    tekstmappe.mkdir(exist_ok=True)
    for pdf in sorted(MAPPE.glob("*.pdf")):
        txt = tekstmappe / f"{pdf.stem}.txt"
        if not txt.exists():
            subprocess.run(["pdftotext", "-layout", pdf, txt], check=True)
            print(f"Tekst udtrukket fra {pdf.name}")


if __name__ == "__main__":
    main()
