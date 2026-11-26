"""Fælles stier, perioder og hjælpefunktioner til dataindsamlingen."""

from pathlib import Path

import pandas as pd
import requests

ROD = Path(__file__).resolve().parents[1]
RAA = ROD / "data" / "raa"
BEHANDLET = ROD / "data" / "behandlet"
RESULTATER = ROD / "analyse" / "resultater"
FIGURER = ROD / "opgave" / "figurer"
TABELLER = ROD / "opgave" / "tabeller"

# Data cut-off fra aftalepapiret. Alt hentes til og med denne dato.
START = "2016-06-01"
CUTOFF = "2026-09-30"

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def hent(url: str, headers: dict | None = None, **kwargs) -> requests.Response:
    svar = requests.get(url, headers=HEADERS | (headers or {}), timeout=60, **kwargs)
    svar.raise_for_status()
    return svar


def gem(df: pd.DataFrame, sti: Path) -> None:
    sti.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(sti, float_format="%.10g")
    print(f"Gemt {sti.relative_to(ROD)} ({len(df)} rækker, {df.index.min()} til {df.index.max()})")


def tal(x: float, d: int = 2, pct: bool = False) -> str:
    """Tal med dansk decimalkomma til LaTeX. Procenter ganges med 100."""
    if x is None or pd.isna(x):
        return "--"
    v = round(x * 100 if pct else x, d)
    # {,} giver decimalkomma uden ekstra mellemrum både i tekst og i matematik.
    tekst = f"{abs(v):,.{d}f}".replace(",", "X").replace(".", "{,}").replace("X", ".")
    return f"$-${tekst}" if v < 0 else tekst


def gem_tabel(navn: str, hoved: list[str], rækker: list[list[str]], justering: str) -> None:
    """Skriver en booktabs-tabel uden caption, som afsnittet selv sætter rundt om med \\input."""
    linjer = [f"\\begin{{tabular}}{{@{{}}{justering}@{{}}}}", "\\toprule", " & ".join(hoved) + " \\\\", "\\midrule"]
    for r in rækker:
        linjer.append("\\midrule" if r == ["--midrule--"] else " & ".join(r) + " \\\\")
    linjer += ["\\bottomrule", "\\end{tabular}", ""]
    TABELLER.mkdir(parents=True, exist_ok=True)
    (TABELLER / f"{navn}.tex").write_text("\n".join(linjer), encoding="utf-8")
    print(f"Gemt {(TABELLER / f'{navn}.tex').relative_to(ROD)}")


def gem_makroer(navn: str, makroer: dict[str, str]) -> None:
    """Skriver nøgletal som LaTeX-makroer, så teksten altid følger beregningerne."""
    linjer = ["% Genereret af analyse-scripts. Ret ikke i hånden."]
    linjer += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in makroer.items()] + [""]
    TABELLER.mkdir(parents=True, exist_ok=True)
    (TABELLER / f"{navn}.tex").write_text("\n".join(linjer), encoding="utf-8")
    print(f"Gemt {(TABELLER / f'{navn}.tex').relative_to(ROD)}")


def dansk_akse(ax) -> None:
    """Decimalkomma på y-aksen i figurerne."""
    from matplotlib.ticker import FuncFormatter

    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
