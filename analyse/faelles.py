"""Fælles stier, perioder og hjælpefunktioner til dataindsamlingen."""

from pathlib import Path

import pandas as pd
import requests

ROD = Path(__file__).resolve().parents[1]
RAA = ROD / "data" / "raa"
BEHANDLET = ROD / "data" / "behandlet"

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
