"""Kapitalstruktur og rating: er Ørsted overkapitaliseret, og hvad koster ratingkapacitet?

1. Kreditnøgletallet FFO / justeret nettogæld pr. kvartal fra Ørsteds nøgletalsark mod Ørsteds
   egen grænse på 30 pct.
2. Fremskrivning af den justerede nettogæld fra 30. juni 2026 til udgangen af 2027 ud fra
   Ørsteds investeringsplan. Bruttoinvesteringer er 145 mia. kr. i 2025 til 2027 ifølge
   emissionsprospektet og midtpunktet af guidance på 50 til 55 mia. kr. i 2026 ifølge
   delårsrapporten for H1 2026. FFO er konsensus for EBITDA ganget med forholdet mellem FFO og
   EBITDA de seneste 12 måneder, som i beregn_wacc.py. Arbejdskapital, tax equity,
   partnerfinansiering og udbytte er holdt uden for. Scenarierne er ingen yderligere frasalg,
   resten af frasalgsprogrammet på over 35 mia. kr. gennemført, og udgangspunkt i tallene pr.
   30. september 2026, som er offentliggjort efter cut-off.
3. Prisen på ratingkapacitet. Én krone hybrid tæller som en halv krone egenkapital hos Moody's
   og Fitch. Alternativet med samme ratingeffekt er en halv krone egenkapital og en halv krone
   seniorgæld. Prisen sammenlignes både med CAPM-omkostningerne fra afsnit 5 og med den ekstra
   skattefordel, som er den del, der skaber værdi efter Modigliani og Miller.

Kør efter beregn_wacc.py: uv run analyse/kapitalstruktur.py
"""

import matplotlib.pyplot as plt
import pandas as pd

from beregn_wacc import FFO_GRAENSE, SKAT, mia
from faelles import BEHANDLET, CUTOFF, FIGURER, RAA, RESULTATER, ROD, dansk_akse, gem, gem_makroer, gem_tabel, tal

INVESTERINGER_2025_2027 = 145_000
INVESTERINGER_2026 = 52_500
FRASALG_MAAL_2025_2026 = 35_000
HYBRID_2019_EUR = 600
EGENKAPITALANDEL = 0.5
KVARTALER = ["Q1", "Q2", "Q3", "Q4"]


def noegletal() -> pd.DataFrame:
    return pd.read_csv(BEHANDLET / "orsted_noegletal.csv")


def serie(nt: pd.DataFrame, ark: str, navn: str) -> pd.Series:
    return nt[(nt["ark"] == ark) & (nt["noegletal"] == navn)].set_index("periode")["vaerdi"]


def kvartalsnavn(aar: int, q: int) -> str:
    return f"Q{q} {aar}"


def kreditnoegletal(nt: pd.DataFrame) -> pd.DataFrame:
    """FFO / justeret nettogæld og nettogæld pr. kvartal. Markerer kvartaler efter cut-off."""
    ratio = serie(nt, "Balance sheet highlights", "FFO1 / adjusted interest-bearing net debt3, 5")
    adj = serie(nt, "Balance sheet highlights", "Adjusted interest-bearing net debt3")
    nibd = serie(nt, "Balance sheet highlights", "Net interest-bearing debt")
    rækker = []
    for periode in ratio.index:
        if not periode.startswith("Q"):
            continue
        q, aar = int(periode[1]), int(periode[3:])
        slut = pd.Timestamp(aar, 3 * q, 1) + pd.offsets.MonthEnd(0)
        rækker.append(
            {
                "periode": periode,
                "dato": slut,
                "ffo_ratio": ratio[periode],
                "adj_nibd": adj.get(periode),
                "nibd": nibd.get(periode),
                "ffo_ltm": ratio[periode] * adj.get(periode),
                "efter_cutoff": slut >= pd.Timestamp(CUTOFF),
            }
        )
    return pd.DataFrame(rækker).set_index("periode").sort_values("dato")


def fremskrivning(nt: pd.DataFrame, wacc: pd.Series) -> tuple[pd.DataFrame, dict]:
    """Justeret nettogæld ved udgangen af 2027 i tre scenarier."""
    cf = lambda navn: serie(nt, "Balance sheet highlights", navn)  # noqa: E731
    inv_2025 = -cf("Gross investments")["FY2025"]
    inv_h1_2026 = -(cf("Gross investments")["Q1 2026"] + cf("Gross investments")["Q2 2026"])
    frasalg_2025 = cf("Divestments")["FY2025"]
    frasalg_h1_2026 = cf("Divestments")["Q1 2026"] + cf("Divestments")["Q2 2026"]
    frasalg_rest = max(FRASALG_MAAL_2025_2026 - frasalg_2025 - frasalg_h1_2026, 0)

    konsensus = pd.read_csv(RAA / "konsensus" / "orsted_konsensus_2026-10-26.csv", index_col=0)
    ffo_pr_ebitda = wacc["ffo_ltm"] / wacc["ebitda_ltm"]
    ffo_2026 = konsensus.loc["EBITDA incl. new partnership agrmts.", "2026e"] * ffo_pr_ebitda
    ffo_2027 = wacc["ffo_2027e"]
    start = wacc["adj_nibd_q2"]

    inv_q3_2026 = -cf("Gross investments")["Q3 2026"]
    inv_2027 = INVESTERINGER_2025_2027 - inv_2025 - INVESTERINGER_2026
    kapacitet = ffo_2027 / FFO_GRAENSE
    scenarier = {
        "basis": (start, INVESTERINGER_2026 - inv_h1_2026, 0.0, ffo_2026 / 2),
        "frasalg_gennemfoert": (start, INVESTERINGER_2026 - inv_h1_2026, frasalg_rest, ffo_2026 / 2),
        "start_q3": (
            serie(nt, "Balance sheet highlights", "Adjusted interest-bearing net debt3")["Q3 2026"],
            INVESTERINGER_2026 - inv_h1_2026 - inv_q3_2026,
            0.0,
            ffo_2026 / 4,
        ),
    }
    rækker = {}
    for navn, (udgangspunkt, inv_2026_rest, frasalg, ffo_2026_rest) in scenarier.items():
        slut = udgangspunkt + inv_2026_rest + inv_2027 - frasalg - ffo_2026_rest - ffo_2027
        rækker[navn] = {
            "start_adj_nibd": udgangspunkt,
            "investeringer_2026_rest": inv_2026_rest,
            "investeringer_2027": inv_2027,
            "frasalg": frasalg,
            "ffo_2026_rest": ffo_2026_rest,
            "ffo_2027": ffo_2027,
            "slut_adj_nibd": slut,
            "ffo_ratio_2027": ffo_2027 / slut,
            "luft": kapacitet - slut,
        }
    df = pd.DataFrame(rækker).T
    info = {
        "inv_2025": inv_2025,
        "inv_h1_2026": inv_h1_2026,
        "frasalg_2025": frasalg_2025,
        "frasalg_h1_2026": frasalg_h1_2026,
        "frasalg_rest": frasalg_rest,
        "ffo_2026e": ffo_2026,
        "kapacitet_2027": kapacitet,
    }
    return df, info


def ratingkapacitet(wacc: pd.Series) -> pd.DataFrame:
    """Årlig omkostning pr. krone ratingneutral finansiering i pct. af beløbet."""
    k_d, k_h, k_e = wacc["k_d"], wacc["k_h"], wacc["maal_k_e"]
    capm_hybrid = k_h * (1 - SKAT)
    capm_alternativ = EGENKAPITALANDEL * k_e + (1 - EGENKAPITALANDEL) * k_d * (1 - SKAT)
    skat_hybrid = SKAT * k_h
    skat_alternativ = SKAT * (1 - EGENKAPITALANDEL) * k_d
    return pd.DataFrame(
        {
            "hybrid": {"capm_omkostning": capm_hybrid, "skattefordel": skat_hybrid},
            "egenkapital_og_senior": {"capm_omkostning": capm_alternativ, "skattefordel": skat_alternativ},
        }
    ).T


def figur(kredit: pd.DataFrame, frem: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(8, 3.6))
    før = kredit[~kredit["efter_cutoff"]]
    efter = kredit[kredit["efter_cutoff"]]
    ax.plot(før["dato"], før["ffo_ratio"] * 100, marker="o", color="C0", label="FFO / justeret nettogæld")
    if not efter.empty:
        ax.plot(
            pd.concat([før.tail(1), efter])["dato"],
            pd.concat([før.tail(1), efter])["ffo_ratio"] * 100,
            marker="o",
            ls=":",
            color="C0",
            label="Efter cut-off",
        )
    slut = pd.Timestamp("2027-12-31")
    for navn, farve, tekst in [
        ("basis", "C3", "Fremskrevet, basis"),
        ("frasalg_gennemfoert", "C2", "Fremskrevet, frasalg gennemført"),
    ]:
        ax.plot(
            [før["dato"].iloc[-1], slut],
            [før["ffo_ratio"].iloc[-1] * 100, frem.loc[navn, "ffo_ratio_2027"] * 100],
            ls="--",
            color=farve,
            label=tekst,
        )
    ax.axhline(FFO_GRAENSE * 100, color="black", lw=0.8)
    ax.text(kredit["dato"].iloc[0], FFO_GRAENSE * 100 + 1, "Ørsteds grænse 30 pct.", fontsize=8)
    ax.set_ylabel("Pct.")
    dansk_akse(ax)
    ax.legend(fontsize=8, loc="upper left", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    FIGURER.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURER / "kreditnoegletal.pdf")
    print(f"Gemt {(FIGURER / 'kreditnoegletal.pdf').relative_to(ROD)}")


def main() -> None:
    nt = noegletal()
    wacc = pd.read_csv(RESULTATER / "wacc.csv", index_col=0)["vaerdi"]
    kredit = kreditnoegletal(nt)
    gem(kredit, RESULTATER / "kreditnoegletal.csv")
    frem, info = fremskrivning(nt, wacc)
    gem(frem, RESULTATER / "fremskrivning_2027.csv")
    pris = ratingkapacitet(wacc)
    gem(pris, RESULTATER / "ratingkapacitet.csv")
    figur(kredit, frem)

    valuta = pd.read_csv(RAA / "kurser" / "ecb_valutakurser.csv", index_col=0, parse_dates=True).loc[:CUTOFF]
    dkk_eur = float(valuta["DKK_per_EUR"].iloc[-1])
    tabt_andel = EGENKAPITALANDEL * HYBRID_2019_EUR * dkk_eur
    basis = frem.loc["basis"]
    ratio_uden_hybrid = basis["ffo_2027"] / (basis["slut_adj_nibd"] + tabt_andel)

    aktiv = pd.read_csv(RESULTATER / "aktivbetaer.csv")
    peers = aktiv[(aktiv["frekvens"] == "ugentlig") & (aktiv["periode"] == "seneste_5_aar")].set_index("selskab")
    strukturer = pd.read_csv(RESULTATER / "kapitalstrukturer.csv", index_col=0)

    navne = {
        "basis": "Basis",
        "frasalg_gennemfoert": "Frasalgsprogram gennemført",
        "start_q3": "Fra 30.\\ september 2026",
    }
    rækker = []
    for s, r in frem.iterrows():
        rækker.append(
            [
                navne[s],
                mia(r["start_adj_nibd"]),
                mia(r["investeringer_2026_rest"] + r["investeringer_2027"]),
                mia(r["frasalg"]),
                mia(r["ffo_2026_rest"] + r["ffo_2027"]),
                mia(r["slut_adj_nibd"]),
                tal(r["ffo_ratio_2027"], 1, True),
                mia(r["luft"]),
            ]
        )
    gem_tabel(
        "fremskrivning",
        ["Scenarie", "Start", "Investeringer", "Frasalg", "FFO", "Slut 2027", "FFO-nøgletal", "Luft"],
        rækker,
        "lrrrrrrr",
    )

    rækker = [
        [
            "Hybrid",
            tal(pris.loc["hybrid", "capm_omkostning"], 2, True),
            tal(pris.loc["hybrid", "skattefordel"], 2, True),
        ],
        [
            "Halvt egenkapital, halvt seniorgæld",
            tal(pris.loc["egenkapital_og_senior", "capm_omkostning"], 2, True),
            tal(pris.loc["egenkapital_og_senior", "skattefordel"], 2, True),
        ],
        ["--midrule--"],
        [
            "Forskel",
            tal(
                pris.loc["egenkapital_og_senior", "capm_omkostning"] - pris.loc["hybrid", "capm_omkostning"],
                2,
                True,
            ),
            tal(pris.loc["hybrid", "skattefordel"] - pris.loc["egenkapital_og_senior", "skattefordel"], 2, True),
        ],
    ]
    gem_tabel("ratingkapacitet", ["Finansiering", "Omkostning efter skat", "Skattefordel"], rækker, "lrr")

    q2, q3 = kredit.loc["Q2 2026"], kredit.loc["Q3 2026"]
    forskel_capm = pris.loc["egenkapital_og_senior", "capm_omkostning"] - pris.loc["hybrid", "capm_omkostning"]
    forskel_skat = pris.loc["hybrid", "skattefordel"] - pris.loc["egenkapital_og_senior", "skattefordel"]
    hybrid_dkk = HYBRID_2019_EUR * dkk_eur
    makroer = {
        "ffoRatioQto": tal(q2["ffo_ratio"], 1, True),
        "ffoRatioQtre": tal(q3["ffo_ratio"], 1, True),
        "adjNibdQtre": mia(q3["adj_nibd"]),
        "ffoRatioMin": tal(kredit.loc[~kredit["efter_cutoff"], "ffo_ratio"].min(), 1, True),
        "ffoRatioMinPeriode": kredit.loc[~kredit["efter_cutoff"], "ffo_ratio"].idxmin(),
        "adjNibdKapacitet": mia(info["kapacitet_2027"]),
        "luftQto": mia(info["kapacitet_2027"] - wacc["adj_nibd_q2"]),
        "invAarFem": mia(info["inv_2025"]),
        "invHetSeks": mia(info["inv_h1_2026"]),
        "invRest": mia(frem.loc["basis", "investeringer_2026_rest"] + frem.loc["basis", "investeringer_2027"]),
        "invHtoSeks": mia(frem.loc["basis", "investeringer_2026_rest"]),
        "invSyv": mia(frem.loc["basis", "investeringer_2027"]),
        "frasalgFem": mia(info["frasalg_2025"]),
        "frasalgHetSeks": mia(info["frasalg_h1_2026"]),
        "frasalgRest": mia(info["frasalg_rest"]),
        "ffoSeksE": mia(info["ffo_2026e"]),
        "slutAdjBasis": mia(basis["slut_adj_nibd"]),
        "ffoRatioBasis": tal(basis["ffo_ratio_2027"], 1, True),
        "ffoRatioStartQtre": tal(frem.loc["start_q3", "ffo_ratio_2027"], 1, True),
        "luftStartQtre": mia(frem.loc["start_q3", "luft"]),
        "ffoRestBasis": mia(basis["ffo_2026_rest"] + basis["ffo_2027"]),
        "ffoRatioFrasalg": tal(frem.loc["frasalg_gennemfoert", "ffo_ratio_2027"], 1, True),
        "luftBasis": mia(basis["luft"]),
        "luftFrasalg": mia(frem.loc["frasalg_gennemfoert", "luft"]),
        "tabtAndel": mia(tabt_andel),
        "ffoRatioUdenHybrid": tal(ratio_uden_hybrid, 1, True),
        "hybridDkk": mia(hybrid_dkk),
        "ratingCapmHybrid": tal(pris.loc["hybrid", "capm_omkostning"], 2, True),
        "ratingCapmAlternativ": tal(pris.loc["egenkapital_og_senior", "capm_omkostning"], 2, True),
        "ratingCapmForskel": tal(forskel_capm, 2, True),
        "ratingSkatForskel": tal(forskel_skat, 2, True),
        "ratingCapmMio": tal(forskel_capm * hybrid_dkk, 0),
        "ratingSkatMio": tal(forskel_skat * hybrid_dkk, 0),
        "wHpeers": tal(peers.drop(index="orsted")["w_H"].mean(), 1, True),
        "wHorstedFemAar": tal(peers.loc["orsted", "w_H"], 1, True),
        "wHMaalTo": tal(strukturer.loc["maal", "w_H"], 1, True),
    }
    gem_makroer("tal_kapitalstruktur", makroer)

    pd.set_option("display.width", 200)
    print(kredit.drop(columns="dato").round(3).to_string())
    print(frem.round(1).to_string())
    print(pris.round(4).to_string())
    print(pd.Series(info).round(1).to_string())
    print(f"Ratio uden hybridens egenkapitalandel: {ratio_uden_hybrid:.3f}")


if __name__ == "__main__":
    main()
