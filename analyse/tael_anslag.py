"""Anslag i opgaven efter rammestudieordningen for SAMF, afsnit 6.8.

Hovedteksten tæller med fodnoter, tabeller, ligninger og formler. Forside,
indholdsfortegnelse, litteraturliste, figurer og bilag tæller ikke med.
Bilagene tælles for sig, fordi fagstudieordningen begrænser dem til 12 sider
for to studerende.
"""

import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

ROD = Path(__file__).resolve().parents[1]
UD = ROD / "opgave" / "tabeller" / "tal_anslag.tex"

NORMALSIDE = 2400
MAKS = 54_000
MAKS_BILAG = 28_800


def byg_taelleversion(mappe: Path) -> str:
    """Oversætter opgaven uden forside, figurer og litteraturliste og returnerer teksten."""
    kilde = mappe / "taelling.tex"
    kilde.write_text("\\def\\taelling{}\n\\input{opgave/opgave.tex}\n")
    bygning = subprocess.run(
        ["tectonic", "-Z", f"search-path={ROD}", "--outdir", str(mappe), str(kilde)],
        cwd=ROD,
        capture_output=True,
        text=True,
    )
    if bygning.returncode:
        sys.exit(bygning.stderr)
    resultat = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", str(mappe / "taelling.pdf"), "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    return resultat.stdout


def anslag(tekst: str) -> int:
    tekst = unicodedata.normalize("NFKC", tekst)
    return len(re.sub(r"\s+", " ", tekst).strip())


def tal(x: float, d: int = 0) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", "{,}").replace("X", ".")


def main() -> None:
    with tempfile.TemporaryDirectory() as mappe:
        tekst = byg_taelleversion(Path(mappe))
    hoved, _, rest = tekst.partition("LITTERATURSTART")
    _, _, bilag = rest.partition("BILAGSTART")
    n, n_bilag = anslag(hoved), anslag(bilag)

    UD.write_text(
        "% Genereret af analyse/tael_anslag.py. Ret ikke i hånden.\n"
        f"\\newcommand{{\\anslag}}{{{tal(n)}}}\n"
        f"\\newcommand{{\\normalsider}}{{{tal(n / NORMALSIDE, 1)}}}\n"
        f"\\newcommand{{\\anslagBilag}}{{{tal(n_bilag)}}}\n"
        f"\\newcommand{{\\normalsiderBilag}}{{{tal(n_bilag / NORMALSIDE, 1)}}}\n"
    )
    print(f"Hovedtekst: {n:,} anslag, {n / NORMALSIDE:.1f} normalsider, grænse {MAKS:,}")
    print(f"Bilag: {n_bilag:,} anslag, {n_bilag / NORMALSIDE:.1f} normalsider, grænse {MAKS_BILAG:,}")
    print(f"Gemt {UD.relative_to(ROD)}")
    if n > MAKS or n_bilag > MAKS_BILAG:
        sys.exit("Opgaven overskrider grænsen.")


if __name__ == "__main__":
    main()
