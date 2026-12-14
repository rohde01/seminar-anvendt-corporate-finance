# Seminar: Anvendt Corporate Finance

Økonomisk Institut, Københavns Universitet · Kandidatseminar · Efterår 2026 · 7,5 ECTS  
Kursuskode AØKK08345U · [Kursusbeskrivelse](https://kurser.ku.dk/course/a%C3%98kk08345u)

## Indhold

Dette repository samler materiale til seminaret, herunder data, analyser, beregninger og opgaveudkast.

## Struktur

```
.
├── docs/        # Kursusbeskrivelse og andet kursusmateriale
├── data/        # Rådata og behandlede datasæt, se data/README.md
├── analyse/     # Scripts til dataindsamling og analyser. Resultater i analyse/resultater
├── opgave/      # Seminaropgave og udkast. Tabeller og figurer genereres af analyse-scripts
└── README.md
```

Scripts køres med [uv](https://docs.astral.sh/uv/), fx `uv run analyse/byg_afkast.py`. Rækkefølgen og kilderne står i [data/README.md](data/README.md).

## Analyse

Analysen køres med seks scripts i denne rækkefølge, og til sidst tælles anslagene:

```bash
uv run analyse/estimer_beta.py
uv run analyse/estimer_obligationsrenter.py
uv run analyse/beregn_wacc.py
uv run analyse/implicit_kapitalomkostning.py
uv run analyse/kapitalstruktur.py
uv run analyse/hybridbeslutning.py
uv run analyse/tael_anslag.py
```

| Script | Indhold |
| --- | --- |
| `estimer_beta.py` | Betaer for Ørsted og peers, rullende betaer, Chow- og sup-F-test for brud |
| `estimer_obligationsrenter.py` | Renter, Z- og I-spænd for EUR-obligationerne og betaer for gæld og hybrider |
| `beregn_wacc.py` | Risikofri rente, markedsrisikopræmie, aktivbetaer, Vasicek, vægte og WACC |
| `implicit_kapitalomkostning.py` | Implicit egenkapitalomkostning efter Gebhardt, Lee og Swaminathan |
| `kapitalstruktur.py` | Kreditnøgletal, fremskrivning til 2027 og prisen på ratingkapacitet |
| `hybridbeslutning.py` | Margin på en ny hybrid, de tre muligheder for hybriden og break-even for omdømmet |
| `tael_anslag.py` | Anslag i hovedtekst og bilag efter rammestudieordningen til forsiden. Kræver tectonic og pdftotext |

Resultaterne gemmes som CSV i `analyse/resultater`. Tabeller og nøgletal skrives som LaTeX til `opgave/tabeller` og figurer til `opgave/figurer`. Teksten i opgaven bruger nøgletallene som makroer, så den følger beregningerne. Opgaven kompileres fra roden af repositoriet, fx med `tectonic -Z search-path=. opgave/opgave.tex`.

Hovedresultater pr. 30. september 2026:

| | Værdi |
| --- | --- |
| Risikofri rente, AAA 10 år | 3,65 pct. |
| Markedsrisikopræmie | 5,00 pct. |
| Aktivbeta, Vasicek | 0,65 |
| Gældsomkostning, 10 år | 5,05 pct. |
| Hybridomkostning | 5,62 pct. |
| Gældsandel ved målstruktur | 24,0 pct. |
| WACC efter skat ved målstruktur | 6,74 pct., spænd 6,24 til 7,24 pct. |
| WACC omregnet til USD | 8,43 pct. mod Ørsteds 6,00 til 7,00 pct. |
| Implicit egenkapitalomkostning | 7,97 pct. mod 7,42 pct. med CAPM |

## Forfatter

Carl-Emil Rohde og Mathilde Sanbeck
