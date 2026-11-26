"""Beregner den implicitte kapitalomkostning i Ørsteds aktiekurs efter Gebhardt, Lee og Swaminathan (2001).

Egenkapitalens værdi er bogført værdi plus nutidsværdien af residualindkomsten:

    P = B0 + sum_{t=1}^{T-1} (ROE_t - r) B_{t-1} / (1+r)^t + (ROE_T - r) B_{T-1} / (r (1+r)^{T-1})

ROE for 2026 til 2028 kommer fra analytikerkonsensus. Derefter fader ROE lineært til et langsigtet
niveau i år T = 12. Resultat til aktionærerne er resultat efter skat minus hybridkuponer og
minoritetsinteressernes andel de seneste 12 måneder. Bogført værdi vokser med det tilbageholdte
resultat (clean surplus).

Værdien beregnes pr. 31. december 2025 og forrentes til 30. september 2026 med r, fordi der ikke er
udbetalt udbytte i mellemtiden. Konsensus er fra 26. oktober 2026, knap fire uger efter cut-off.

Kør efter beregn_wacc.py: uv run analyse/implicit_kapitalomkostning.py
"""

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from beregn_wacc import SKAT
from faelles import BEHANDLET, RAA, RESULTATER, gem, gem_makroer, gem_tabel, tal

T = 12
AAR_TIL_CUTOFF = 0.75
UDLODNING = 0.40  # Antaget udlodningsandel. Ørsted vil genoptage udbytte fra regnskabsåret 2026.
LANGSIGTET_ROE = 0.10  # Hovedscenarie. Svarer til et forsyningsselskab uden vedvarende merafkast.
ROE_SCENARIER = [0.08, 0.10, 0.12, None]  # None betyder fade til r, dvs. ingen residualindkomst efter år T.
UDLODNING_SCENARIER = [0.0, 0.40, 0.60]


def input_data() -> dict:
    nt = pd.read_csv(BEHANDLET / "orsted_noegletal.csv")
    resultat = nt[nt["ark"] == "P&L_IFRS"].pivot_table(index="periode", columns="noegletal", values="vaerdi")
    ltm = ["Q3 2025", "Q4 2025", "Q1 2026", "Q2 2026"]
    minoritet = resultat.loc[ltm, "Non-controlling interests"].sum()
    hybrid = resultat.loc[ltm, "Interests and costs, hybrid capital owners of Ørsted A/S"].sum()
    egenkapital = nt[
        (nt["ark"] == "Liabilities") & (nt["noegletal"] == "Equity attributable to shareholders in Ørsted A/S")
    ]
    b0 = float(egenkapital.loc[egenkapital["periode"] == "31 December 2025", "vaerdi"].iloc[0])
    konsensus = pd.read_csv(RAA / "konsensus" / "orsted_konsensus_2026-10-26.csv", index_col=0)
    efter_skat = konsensus.loc["Profit after tax", ["2026e", "2027e", "2028e"]].astype(float)
    wacc = pd.read_csv(RESULTATER / "wacc.csv", index_col=0)["vaerdi"]
    return {
        "b0": b0,
        "resultat": (efter_skat - minoritet - hybrid).to_numpy(),
        "resultat_efter_skat": efter_skat.to_numpy(),
        "minoritet_ltm": minoritet,
        "hybrid_ltm": hybrid,
        "markedsvaerdi": wacc["E"],
        "wacc": wacc,
    }


def værdi(r: float, b0: float, resultat: np.ndarray, langsigtet: float | None, udlodning: float) -> float:
    b = [b0]
    roe = []
    for ni in resultat:
        roe.append(ni / b[-1])
        b.append(b[-1] + (1 - udlodning) * ni)
    slut = r if langsigtet is None else langsigtet
    roe += list(np.linspace(roe[-1], slut, T - len(resultat) + 1)[1:])
    while len(b) < T:
        b.append(b[-1] * (1 + (1 - udlodning) * roe[len(b) - 1]))
    pv = b0
    for t in range(1, T):
        pv += (roe[t - 1] - r) * b[t - 1] / (1 + r) ** t
    pv += (roe[T - 1] - r) * b[T - 1] / (r * (1 + r) ** (T - 1))
    return pv * (1 + r) ** AAR_TIL_CUTOFF


def etiket(langsigtet: float | None) -> str:
    return "r" if langsigtet is None else f"{langsigtet:.2f}"


def icc(d: dict, langsigtet: float | None = LANGSIGTET_ROE, udlodning: float = UDLODNING) -> float:
    return brentq(lambda r: værdi(r, d["b0"], d["resultat"], langsigtet, udlodning) - d["markedsvaerdi"], 0.01, 0.30)


def main() -> None:
    d = input_data()
    w = d["wacc"]
    roe = d["resultat"] / np.array(
        [d["b0"], d["b0"] + (1 - UDLODNING) * d["resultat"][0], d["b0"] + (1 - UDLODNING) * d["resultat"][:2].sum()]
    )
    print("Resultat til aktionærer 2026e-2028e:", d["resultat"].round(0), "ROE:", roe.round(4))

    rækker = []
    for langsigtet in ROE_SCENARIER:
        for udlodning in UDLODNING_SCENARIER:
            r = icc(d, langsigtet, udlodning)
            rækker.append({"langsigtet_roe": etiket(langsigtet), "udlodning": udlodning, "icc": r})
    scenarier = pd.DataFrame(rækker).set_index(["langsigtet_roe", "udlodning"])
    gem(scenarier, RESULTATER / "icc_scenarier.csv")

    # Implicit WACC med den faktiske kapitalstruktur, som markedskursen afspejler.
    struktur = pd.read_csv(RESULTATER / "kapitalstrukturer.csv", index_col=0).loc["faktisk"]
    k_e = icc(d)
    implicit = struktur["w_E"] * k_e + (struktur["w_H"] * w["k_h"] + struktur["w_D"] * w["k_d"]) * (1 - SKAT)
    oversigt = pd.Series(
        {
            "icc": k_e,
            "capm_k_e_faktisk": w["faktisk_k_e"],
            "implicit_wacc_faktisk": implicit,
            "capm_wacc_faktisk": w["faktisk_wacc"],
            "b0": d["b0"],
            "minoritet_ltm": d["minoritet_ltm"],
            "hybrid_ltm": d["hybrid_ltm"],
            **{f"roe_{2026 + i}e": x for i, x in enumerate(roe)},
            **{f"resultat_{2026 + i}e": x for i, x in enumerate(d["resultat"])},
        },
        name="vaerdi",
    ).rename_axis("noegle")
    gem(oversigt.to_frame(), RESULTATER / "icc.csv")

    hoved = ["Langsigtet ROE \\textbackslash{} udlodning", *[tal(u, 0, True) + " pct." for u in UDLODNING_SCENARIER]]
    tabel = []
    for langsigtet in ROE_SCENARIER:
        nøgle = etiket(langsigtet)
        tekst = "Lig $r$" if langsigtet is None else tal(langsigtet, 0, True) + " pct."
        tabel.append([tekst, *[tal(scenarier.loc[(nøgle, u), "icc"], 2, True) for u in UDLODNING_SCENARIER]])
    gem_tabel("icc", hoved, tabel, "lrrr")

    gem_makroer(
        "tal_icc",
        {
            "icc": tal(k_e, 2, True),
            "iccLav": tal(scenarier.loc[("0.08", UDLODNING), "icc"], 2, True),
            "iccHoej": tal(scenarier.loc[("0.12", UDLODNING), "icc"], 2, True),
            "iccFadeR": tal(scenarier.loc[("r", UDLODNING), "icc"], 2, True),
            "implicitWacc": tal(implicit, 2, True),
            "kEcapmFaktisk": tal(w["faktisk_k_e"], 2, True),
            "waccCapmFaktisk": tal(w["faktisk_wacc"], 2, True),
            "iccMerpraemie": tal((k_e - w["faktisk_k_e"]) * 1e4, 0),
            "roeSeksogtyve": tal(roe[0], 1, True),
            "roeSyvogtyve": tal(roe[1], 1, True),
            "roeOtteogtyve": tal(roe[2], 1, True),
            "prisTilBog": tal(d["markedsvaerdi"] / d["b0"], 2),
            "bNul": tal(d["b0"] / 1000, 1),
            "minoritetLtm": tal(d["minoritet_ltm"] / 1000, 2),
            "hybridLtm": tal(d["hybrid_ltm"] / 1000, 2),
            "udlodning": tal(UDLODNING, 0, True),
            "langsigtetRoe": tal(LANGSIGTET_ROE, 0, True),
            "horisont": str(T),
        },
    )
    print(scenarier.round(4).to_string())
    print(oversigt.round(4).to_string())


if __name__ == "__main__":
    main()
