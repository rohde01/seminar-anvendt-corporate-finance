"""Hybridbeslutningen: indfri og refinansiér, indfri med seniorgæld eller lad hybriden løbe.

Hybriden XS2010036874 på 600 mio. EUR kan indfries 9. december 2027. Ellers nulstilles kuponen
til den 5-årige EUR-swaprente plus 195,2 bp frem til næste step-up 9. december 2032. Analysen
sammenligner de tre muligheder i perioden 2027 til 2032.

1. Swaprenten ved nulstillingen er forwardrenten fra swapkurven 30. september 2026. Den er
   den samme i alle tre muligheder og går ud af sammenligningen mellem dem.
2. Marginen på en ny 5,25-årig hybrid estimeres på to måder. Den første er en regression af
   marginen ved udstedelse på udstedelsesdato, år til første nulstilling og instrumentrating for
   europæiske forsynings- og energiselskaber. Den anden er I-spændet på Ørsteds egne hybrider
   forlænget til 5,25 år plus en nyudstedelsespræmie.
3. Seniorgælden prissættes med I-spændet på Ørsteds seniorobligationer forlænget til 5 år.
4. Nutidsværdien efter skat af kuponerne og udstedelsesomkostningerne diskonteres med
   hybridomkostningen fra afsnit 5, fordi strømmene har samme risiko som hybriden.
5. Kursen på hybriden sammenholdes med værdien ved indfrielse og ved nulstilling, når begge
   diskonteres med Z-spændkurven for Ørsteds øvrige hybrider. Forskellen mellem de to værdier
   er for lille til at udlede en sandsynlighed for indfrielse.
6. Omdømmeomkostningen vurderes som break-even. Det tillæg på Ørsteds næste hybrider, der æder
   besparelsen ved at lade hybriden løbe, sammenholdes med de 19 udeladte calls.

Udstedelsesomkostningerne svarer til gebyrerne på Ørsteds egne udstedelser. Hybriderne fra 2019 og 2021
havde gebyrer på 0,40 og 0,45 pct., og seniorobligationerne med forfald i 2030, 2031 og 2035 0,28 til
0,33 pct. Nyudstedelsespræmien følger Maitra, Salt og Satchell (2018) og er ikke målt for Ørsted.

Kør efter beregn_wacc.py og estimer_obligationsrenter.py: uv run analyse/hybridbeslutning.py
"""

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from beregn_wacc import SKAT, damodaran_spaend
from estimer_obligationsrenter import aaa_kurve, læs_obligationer, påløbne, swapkurve
from faelles import CUTOFF, RAA, RESULTATER, ROD, gem, gem_makroer, gem_tabel, tal
from kapitalstruktur import EGENKAPITALANDEL

ISIN = "XS2010036874"
NOMINEL = 600
MARGIN_NULSTILLING = 0.01952
NULSTILLING = pd.Timestamp("2027-12-09")
STEP_UP = pd.Timestamp("2032-12-09")
AAR_NY_HYBRID = 5.25
NYUDSTEDELSESPRAEMIE = 0.0015
OMKOSTNING_HYBRID = 0.004
OMKOSTNING_SENIOR = 0.003
RATING_ORSTED_HYBRID = "Ba1"
NOTCH = {
    r: i
    for i, r in enumerate(
        ["Aa3", "A1", "A2", "A3", "Baa1", "Baa2", "Baa3", "Ba1", "Ba2", "Ba3", "B1"], start=4
    )
} | {r: i for i, r in enumerate(["AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B+"], start=4)}
PRESSEDE = {
    "Deutsche Pfandbriefbank (pbb)",
    "Aroundtown (ATF Netherlands)",
    "Grand City Properties",
    "Aroundtown (AT Securities)",
    "Unibail-Rodamco-Westfield",
    "Aroundtown",
    "Deutsche Lufthansa",
    "Samhällsbyggnadsbolaget i Norden (SBB)",
    "CPI Property Group",
}


def forward_swap(start: float, løbetid: int) -> tuple[float, np.ndarray]:
    """Forward par-swaprente og diskonteringsfaktorer ud fra årlige par-swaprenter ved cut-off."""
    swap = swapkurve()
    række = swap.loc[:CUTOFF].iloc[-1] / 100
    år = np.arange(1, 31)
    par = np.interp(år, række.index.to_numpy(dtype=float), række.to_numpy())
    df = np.zeros(len(år))
    for i, s in enumerate(par):
        df[i] = (1 - s * df[:i].sum()) / (1 + s)
    log_df = lambda t: np.interp(t, np.r_[0, år], np.log(np.r_[1, df]))  # noqa: E731
    datoer = start + np.arange(0, løbetid + 1)
    d = np.exp(log_df(datoer))
    return float((d[0] - d[-1]) / d[1:].sum()), d


def instrumentrating(tekst: str) -> float:
    if not isinstance(tekst, str):
        return np.nan
    notches = [NOTCH[t.strip("();,")] for t in tekst.split() if t.strip("();,") in NOTCH]
    return float(np.mean(notches)) if notches else np.nan


def nye_hybrider() -> tuple[pd.DataFrame, object, float]:
    d = pd.read_csv(RAA / "hybridmarked" / "nyudstedelser.csv", parse_dates=["udstedt"])
    d = d[d["efter_cutoff"] == "nej"].copy()
    d["notch"] = d["instrumentrating"].map(instrumentrating)
    d["tid"] = (d["udstedt"] - pd.Timestamp("2024-01-01")).dt.days / 365.25
    data = d.dropna(subset=["margin_bp", "notch", "aar_til_reset"])
    model = smf.ols("margin_bp ~ tid + aar_til_reset + notch", data=data).fit(cov_type="HC1")
    ny = pd.DataFrame(
        {
            "tid": [(pd.Timestamp(CUTOFF) - pd.Timestamp("2024-01-01")).days / 365.25],
            "aar_til_reset": [AAR_NY_HYBRID],
            "notch": [NOTCH[RATING_ORSTED_HYBRID]],
        }
    )
    forudsagt = model.get_prediction(ny).summary_frame(alpha=0.05)
    return data, model, forudsagt


def sekundaer(obl: pd.DataFrame) -> dict:
    hyb = obl[(obl["type"] == "hybrid") & (obl.index != ISIN)]
    hæld_h, skær_h = np.polyfit(hyb["aar"].astype(float), hyb["i_spaend"].astype(float), 1)
    sen = obl[obl["type"] == "senior"]
    hæld_s, skær_s = np.polyfit(sen["aar"].astype(float), sen["i_spaend"].astype(float), 1)
    hæld_z, skær_z = np.polyfit(hyb["aar"].astype(float), hyb["z_spaend"].astype(float), 1)
    return {
        "i_hybrid_525": skær_h + hæld_h * AAR_NY_HYBRID,
        "i_senior_5": skær_s + hæld_s * 5,
        "z_hybrid_kurve": (skær_z, hæld_z),
        "i_hybrid_min": float(hyb["i_spaend"].min()),
        "i_hybrid_max": float(hyb["i_spaend"].max()),
    }


def indfrielsessandsynlighed(swap5_fwd: float, z_kurve: tuple[float, float]) -> dict:
    """Værdien af hybriden ved indfrielse og ved nulstilling med samme spændkurve."""
    obl = læs_obligationer().loc[ISIN]
    kurs = pd.read_csv(RAA / "obligationskurser" / f"obl_{ISIN}.csv", index_col=0, parse_dates=True)["luk"]
    kurs = kurs.loc[:CUTOFF]
    dato = kurs.index[-1]
    dirty = kurs.iloc[-1] + påløbne(obl, dato)
    aaa = pd.read_csv(RAA / "renter" / "ecb_aaa_spotrenter.csv", index_col=0, parse_dates=True)
    kurve = aaa_kurve(aaa, dato)
    skær, hæld = z_kurve

    def nv(cf: pd.Series) -> float:
        t = (cf.index - dato).days.to_numpy() / 365.25
        z = skær + hæld * np.clip(t, 1, None)
        return float((cf.to_numpy() * np.exp(-(kurve(t) + z) * t)).sum())

    indfri = pd.Series([obl["kupon_pct"], obl["kupon_pct"] + 100], index=[NULSTILLING - pd.DateOffset(years=1), NULSTILLING])
    indfri = indfri[indfri.index > dato]
    kupon = (swap5_fwd + MARGIN_NULSTILLING) * 100
    datoer = [NULSTILLING + pd.DateOffset(years=k) for k in range(1, 6)]
    løb = pd.concat([indfri.iloc[:-1], pd.Series([obl["kupon_pct"]], index=[NULSTILLING])])
    løb = pd.concat([løb, pd.Series([kupon] * 4 + [kupon + 100], index=datoer)])
    v_indfri, v_løb = nv(indfri), nv(løb)
    t0 = (NULSTILLING - dato).days / 365.25
    return {"dirty": dirty, "v_indfri": v_indfri, "v_loeb": v_løb, "z_kurve_call": skær + hæld * max(t0, 1)}


def annuitet(rente: float, n: int, start: float = 0.0) -> float:
    return float(sum((1 + rente) ** -(start + k) for k in range(1, n + 1)))


def muligheder(swap5_fwd: float, margin_ny: float, i_senior: float, k_h: float) -> pd.DataFrame:
    """Nutidsværdi efter skat 9. december 2027 af kuponer og omkostninger til 2032 i mio. EUR."""
    a = annuitet(k_h, 5)
    mul = {
        "ny_hybrid": (swap5_fwd + margin_ny, OMKOSTNING_HYBRID, True),
        "senior": (swap5_fwd + i_senior, OMKOSTNING_SENIOR, False),
        "loeb": (swap5_fwd + MARGIN_NULSTILLING, 0.0, True),
    }
    rækker = {}
    for navn, (kupon, omk, egenkapital) in mul.items():
        rækker[navn] = {
            "kupon": kupon,
            "margin": kupon - swap5_fwd,
            "omkostning": omk * NOMINEL,
            "nv_efter_skat": kupon * NOMINEL * (1 - SKAT) * a + omk * NOMINEL,
            "egenkapitalandel": EGENKAPITALANDEL if egenkapital else 0.0,
        }
    return pd.DataFrame(rækker).T


def fremtidige_hybrider(dkk_per: dict) -> pd.DataFrame:
    obl = pd.read_csv(ROD / "data" / "obligationer.csv", parse_dates=["foerste_nulstilling"])
    hyb = obl[(obl["type"] == "hybrid") & (obl["isin"] != ISIN)].copy()
    hyb["nominel_eur"] = hyb.apply(
        lambda r: r["nominel_mio"] * (1 if r["valuta"] == "EUR" else dkk_per["GBP"] / dkk_per["EUR"]), axis=1
    )
    hyb["aar_fra_2027"] = (hyb["foerste_nulstilling"] - NULSTILLING).dt.days / 365.25
    return hyb[hyb["aar_fra_2027"] <= 5].sort_values("foerste_nulstilling")


def senior_nominel_eur(dkk_per: dict) -> float:
    obl = pd.read_csv(ROD / "data" / "obligationer.csv")
    sen = obl[obl["type"] == "senior"]
    return float(sum(r["nominel_mio"] * (1 if r["valuta"] == "EUR" else dkk_per["GBP"] / dkk_per["EUR"]) for _, r in sen.iterrows()))


def break_even(besparelse: float, fremtidige: pd.DataFrame, k_h: float) -> tuple[float, float]:
    """Tillæg i bp på de næste hybrider i deres første fem år, der æder besparelsen."""
    pr_bp = sum(
        r["nominel_eur"] * 1e-4 * (1 - SKAT) * annuitet(k_h, 5, r["aar_fra_2027"]) for _, r in fremtidige.iterrows()
    )
    return besparelse / pr_bp, pr_bp


def udeladte_calls() -> pd.DataFrame:
    d = pd.read_csv(RAA / "hybridmarked" / "udeladte_calls.csv", parse_dates=["call_dato"])
    d["presset"] = d["udsteder"].isin(PRESSEDE)
    d["reaktion_maalt"] = ~d["markedsreaktion"].str.startswith("Ingen målt")
    return d


def main() -> None:
    wacc = pd.read_csv(RESULTATER / "wacc.csv", index_col=0)["vaerdi"]
    obl = pd.read_csv(RESULTATER / "obligationer_cutoff.csv", index_col=0)
    valuta = pd.read_csv(RAA / "kurser" / "ecb_valutakurser.csv", index_col=0, parse_dates=True).loc[:CUTOFF].iloc[-1]
    dkk_per = {"EUR": float(valuta["DKK_per_EUR"]), "GBP": float(valuta["DKK_per_EUR"] / valuta["GBP_per_EUR"])}
    k_h = wacc["k_h"]

    t0 = (NULSTILLING - pd.Timestamp(CUTOFF)).days / 365.25
    swap5_fwd, _ = forward_swap(t0, 5)
    swap5_spot = float(swapkurve().loc[:CUTOFF].iloc[-1][5] / 100)

    data, model, forudsagt = nye_hybrider()
    sek = sekundaer(obl)
    margin_reg = float(forudsagt["mean"].iloc[0]) / 1e4
    margin_sek = sek["i_hybrid_525"] + NYUDSTEDELSESPRAEMIE
    margin_ny = (margin_reg + margin_sek) / 2

    p = indfrielsessandsynlighed(swap5_fwd, sek["z_hybrid_kurve"])

    mul = muligheder(swap5_fwd, margin_ny, sek["i_senior_5"], k_h)
    gem(mul, RESULTATER / "hybrid_muligheder.csv")

    fremtidige = fremtidige_hybrider(dkk_per)
    besparelse = mul.loc["ny_hybrid", "nv_efter_skat"] - mul.loc["loeb", "nv_efter_skat"]
    be, pr_bp = break_even(besparelse, fremtidige, k_h)

    a = annuitet(k_h, 5)
    margins = [0.0150, 0.0175, MARGIN_NULSTILLING, 0.0215, 0.0235]
    tillæg = [0, 5, 10, 25, 50]
    gitter = pd.DataFrame(
        {
            d: [
                (m - MARGIN_NULSTILLING) * NOMINEL * (1 - SKAT) * a + OMKOSTNING_HYBRID * NOMINEL - d * pr_bp
                for m in margins
            ]
            for d in tillæg
        },
        index=margins,
    )
    gem(gitter, RESULTATER / "hybrid_foelsomhed.csv")
    break_even_margin = MARGIN_NULSTILLING - OMKOSTNING_HYBRID / ((1 - SKAT) * a)
    pr_bp_nu = NOMINEL * 1e-4 * (1 - SKAT) * a
    besparelse_sek = (margin_sek - MARGIN_NULSTILLING) * 1e4 * pr_bp_nu + OMKOSTNING_HYBRID * NOMINEL

    calls = udeladte_calls()
    gem(calls.set_index("udsteder")[["call_dato", "instrumenttype", "presset", "reaktion_maalt"]], RESULTATER / "udeladte_calls_grupper.csv")

    kap = pd.read_csv(RESULTATER / "fremskrivning_2027.csv", index_col=0)
    tabt_andel = EGENKAPITALANDEL * NOMINEL * dkk_per["EUR"]
    ratio = lambda s, ekstra: kap.loc[s, "ffo_2027"] / (kap.loc[s, "slut_adj_nibd"] + ekstra)  # noqa: E731
    pris_rating = pd.read_csv(RESULTATER / "ratingkapacitet.csv", index_col=0)
    rating_capm = pris_rating.loc["egenkapital_og_senior", "capm_omkostning"] - pris_rating.loc["hybrid", "capm_omkostning"]
    rating_omk_senior = rating_capm * NOMINEL * a
    rating_skat = pris_rating.loc["hybrid", "skattefordel"] - pris_rating.loc["egenkapital_og_senior", "skattefordel"]
    rating_skat_senior = rating_skat * NOMINEL * a
    besparelse_senior = mul.loc["ny_hybrid", "nv_efter_skat"] - mul.loc["senior", "nv_efter_skat"]
    netto_senior = besparelse_senior - rating_skat_senior
    senior_eur = senior_nominel_eur(dkk_per)
    pr_bp_senior = senior_eur * 1e-4 * (1 - SKAT) * a
    spaend_ig = damodaran_spaend("Ba1/BB+") - damodaran_spaend("Baa2/BBB")

    navne = {
        "ny_hybrid": "Indfri og udsted ny hybrid",
        "senior": "Indfri med seniorgæld",
        "loeb": "Lad hybriden løbe",
    }
    omdømme = {"ny_hybrid": "Kutyme holdt", "senior": "Kutyme holdt", "loeb": f"Break-even {tal(be, 0)} bp"}
    rækker = []
    for s, r in mul.iterrows():
        ekstra = 0.0 if r["egenkapitalandel"] else tabt_andel
        rækker.append(
            [
                navne[s],
                tal(r["margin"] * 1e4, 0),
                tal(r["kupon"], 2, True),
                tal(r["nv_efter_skat"], 1),
                tal(ratio("basis", ekstra), 1, True),
                tal(ratio("frasalg_gennemfoert", ekstra), 1, True),
                omdømme[s],
            ]
        )
    gem_tabel(
        "hybrid_muligheder",
        ["Mulighed", "Margin", "Kupon", "NV efter skat", "FFO basis", "FFO frasalg", "Omdømme"],
        rækker,
        "lrrrrrl",
    )

    rækker = [
        [tal(m * 1e4, 0)] + [tal(gitter.loc[m, d], 1) for d in tillæg] for m in margins
    ]
    gem_tabel("hybrid_foelsomhed", ["Ny margin"] + [f"{d} bp" for d in tillæg], rækker, "rrrrrr")

    koef = model.params
    se = model.bse
    rækker = [
        ["Konstant", tal(koef["Intercept"], 1), f"({tal(se['Intercept'], 1)})"],
        ["År siden januar 2024", tal(koef["tid"], 1), f"({tal(se['tid'], 1)})"],
        ["År til første nulstilling", tal(koef["aar_til_reset"], 1), f"({tal(se['aar_til_reset'], 1)})"],
        ["Instrumentrating, notches", tal(koef["notch"], 1), f"({tal(se['notch'], 1)})"],
        ["--midrule--"],
        ["$R^2$", tal(model.rsquared, 2), ""],
        ["Observationer", str(int(model.nobs)), ""],
    ]
    gem_tabel("hybrid_margin", ["", "Koefficient", "Std.fejl"], rækker, "lrr")

    grupper = []
    for (typ, presset), g in calls.groupby(["instrumenttype", "presset"]):
        grupper.append(
            [
                "Bank, AT1" if typ == "AT1" else "Selskab, hybrid",
                "Presset" if presset else "Sund, økonomisk",
                str(len(g)),
                str(int(g["reaktion_maalt"].sum())),
                ", ".join(sorted(set(g["udsteder"].str.replace(r" \(.*\)", "", regex=True)))),
            ]
        )
    gem_tabel("udeladte_calls", ["Udsteder", "Situation", "Antal", "Målt reaktion", "Udstedere"], grupper, r"llrr>{\raggedright\arraybackslash}p{6cm}")

    pr = data.copy()
    pr["aar"] = pr["udstedt"].dt.year
    forsyning_2026 = pr[(pr["aar"] == 2026) & (pr["aar_til_reset"] <= 6.5)]

    makroer = {
        "swapFemSpot": tal(swap5_spot, 2, True),
        "swapFemFwd": tal(swap5_fwd, 2, True),
        "kuponNulstillet": tal(swap5_fwd + MARGIN_NULSTILLING, 2, True),
        "marginNulstilling": tal(MARGIN_NULSTILLING * 1e4, 1),
        "nyeHybriderN": str(int(model.nobs)),
        "nyeHybriderAlle": str(len(pd.read_csv(RAA / "hybridmarked" / "nyudstedelser.csv"))),
        "marginTidKoef": tal(koef["tid"], 0),
        "marginLoebetidKoef": tal(koef["aar_til_reset"], 0),
        "marginNotchKoef": tal(koef["notch"], 0),
        "marginRtwo": tal(model.rsquared, 2),
        "marginReg": tal(margin_reg * 1e4, 0),
        "marginRegLav": tal(forudsagt["mean_ci_lower"].iloc[0], 0),
        "marginRegHoej": tal(forudsagt["mean_ci_upper"].iloc[0], 0),
        "marginSek": tal(margin_sek * 1e4, 0),
        "iHybridSek": tal(sek["i_hybrid_525"] * 1e4, 0),
        "iHybridMin": tal(sek["i_hybrid_min"] * 1e4, 0),
        "iHybridMax": tal(sek["i_hybrid_max"] * 1e4, 0),
        "nip": tal(NYUDSTEDELSESPRAEMIE * 1e4, 0),
        "marginNy": tal(margin_ny * 1e4, 0),
        "marginToNiSeksMin": tal(forsyning_2026["margin_bp"].min(), 0),
        "marginToNiSeksMax": tal(forsyning_2026["margin_bp"].max(), 0),
        "marginToNiSeksMedian": tal(forsyning_2026["margin_bp"].median(), 0),
        "iSeniorFem": tal(sek["i_senior_5"] * 1e4, 0),
        "omkHybrid": tal(OMKOSTNING_HYBRID, 1, True),
        "omkSenior": tal(OMKOSTNING_SENIOR, 1, True),
        "nvNyHybrid": tal(mul.loc["ny_hybrid", "nv_efter_skat"], 1),
        "nvSenior": tal(mul.loc["senior", "nv_efter_skat"], 1),
        "nvLoeb": tal(mul.loc["loeb", "nv_efter_skat"], 1),
        "besparelseLoeb": tal(besparelse, 1),
        "besparelseSenior": tal(besparelse_senior, 1),
        "nettoSenior": tal(netto_senior, 1),
        "seniorStockEur": tal(senior_eur / 1e3, 1),
        "prBpSenior": tal(pr_bp_senior, 1),
        "breakEvenSenior": tal(netto_senior / pr_bp_senior, 0),
        "spaendIg": tal(spaend_ig * 1e4, 0),
        "ratingOmkSenior": tal(rating_omk_senior, 1),
        "ratingSkatSenior": tal(rating_skat_senior, 1),
        "breakEven": tal(be, 0),
        "breakEvenMargin": tal(break_even_margin * 1e4, 0),
        "prBp": tal(pr_bp, 2),
        "prBpNu": tal(pr_bp_nu, 2),
        "faktor": tal(pr_bp / pr_bp_nu, 1),
        "graenseTi": tal(break_even_margin * 1e4 + 10 * pr_bp / pr_bp_nu, 0),
        "seniorForskel": tal((margin_ny - sek["i_senior_5"]) * 1e4, 0),
        "besparelseSek": tal(besparelse_sek, 1),
        "breakEvenSek": tal(besparelse_sek / pr_bp, 0),
        "fremtidigeEur": tal(fremtidige["nominel_eur"].sum(), 0),
        "fremtidigeAntal": str(len(fremtidige)),
        "annuitet": tal(a, 2),
        "zKurveCall": tal(p["z_kurve_call"] * 1e4, 0),
        "zNittenCall": tal(obl.loc[ISIN, "z_spaend"] * 1e4, 0),
        "vIndfri": tal(p["v_indfri"], 2),
        "vLoeb": tal(p["v_loeb"], 2),
        "dirtyNitten": tal(p["dirty"], 2),
        "callsAlle": str(len(calls)),
        "callsSelskab": str(int((calls["instrumenttype"] != "AT1").sum())),
        "callsSelskabPresset": str(int(((calls["instrumenttype"] != "AT1") & calls["presset"]).sum())),
        "callsBankSund": str(int(((calls["instrumenttype"] == "AT1") & ~calls["presset"]).sum())),
        "callsMaalt": str(int(calls["reaktion_maalt"].sum())),
        "ffoMulBasisUden": tal(ratio("basis", tabt_andel), 1, True),
        "ffoMulFrasalgUden": tal(ratio("frasalg_gennemfoert", tabt_andel), 1, True),
    }
    gem_makroer("tal_hybrid", makroer)

    pd.set_option("display.width", 200)
    print(model.summary().tables[1])
    print(forudsagt)
    print(pd.Series(sek).to_string())
    print(pd.Series(p).round(4).to_string())
    print(mul.round(4).to_string())
    print(fremtidige[["isin", "valuta", "nominel_eur", "foerste_nulstilling", "aar_fra_2027"]].to_string())
    print(f"swap5 spot {swap5_spot:.4f} fwd {swap5_fwd:.4f}  margin reg {margin_reg:.4f} sek {margin_sek:.4f} ny {margin_ny:.4f}")
    print(f"besparelse {besparelse:.2f} mio EUR, pr bp {pr_bp:.3f}, break-even {be:.1f} bp, break-even margin {break_even_margin*1e4:.1f}")
    print(f"ratingomk senior {rating_omk_senior:.1f}")
    print(gitter.round(1).to_string())
    print(calls.groupby(["instrumenttype", "presset"]).size())


if __name__ == "__main__":
    main()
