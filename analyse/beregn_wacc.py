"""Beregner Ørsteds WACC pr. data cut-off 30. september 2026.

1. Risikofri rente: 10-årig nulkuponrente fra ECB's AAA-kurve, omregnet til årlig forrentning,
   så den passer med obligationsrenterne.
2. Markedsrisikopræmie: implicitte, historiske og surveybaserede estimater. Det valgte niveau er
   gennemsnittet af de tre tilgange, rundet til nærmeste kvarte procentpoint.
3. Beta: aktivbetaer for peers og for Ørsted selv. Gearingen er markedsværdier fra årsrapporter og
   nøgletalsark. Gælds- og hybridbetaerne er Dimson-betaer for Ørsteds egne obligationer over fem
   år. Ørsteds egen aktivbeta krympes mod peers med Vasicek, fordi den er meget upræcis.
   Aktivbetaen gearres op til målkapitalstrukturen uden skattejustering, svarende til en konstant
   gearingspolitik.
4. Gæld: 10-årig rente på Ørsteds EUR-seniorobligationer fra en lineær kurve for Z-spændet.
5. Hybrid: Z-spændet til nulstilling på de hybrider, der har mindst to år til nulstilling.
6. Vægte: den faktiske kapitalstruktur pr. 30. juni 2026 i markedsværdier og en målstruktur, hvor
   FFO i forhold til justeret nettogæld er 30 pct. i 2027. FFO for 2027 er konsensus for EBITDA
   ganget med forholdet mellem FFO og EBITDA de seneste 12 måneder.

Minoritetsinteresser og tax equity indgår ikke i vægtene. De er 8,3 og 4,2 mia. kr. bogført.

Kør efter estimer_beta.py og estimer_obligationsrenter.py: uv run analyse/beregn_wacc.py
"""

import numpy as np
import pandas as pd

from byg_afkast import FAKTOR_NASDAQ, NYE, SIDSTE_CUM_DAG, TEGNINGSKURS
from faelles import BEHANDLET, CUTOFF, RAA, RESULTATER, ROD, gem, gem_makroer, gem_tabel, tal

SKAT = 0.22  # Dansk selskabsskat. Hybridkuponer er fradragsberettigede ifølge prospekterne (Tax Event).
FFO_GRAENSE = 0.30  # Ørsteds egen politik: FFO / justeret nettogæld over 30 pct.
HOVEDVINDUE = ("ugentlig", "seneste_5_aar")
VINDUER = [
    ("ugentlig", "seneste_2_aar"),
    ("ugentlig", "seneste_5_aar"),
    ("maanedlig", "seneste_5_aar"),
    ("ugentlig", "efter_emission"),
]
VINDUE_FRA = {"seneste_2_aar": "2024-10-01", "seneste_5_aar": "2021-10-01", "efter_emission": "2025-08-11"}
PEERS = ["rwe", "edpr", "iberdrola", "sse"]
NAVNE = {"orsted": "Ørsted", "rwe": "RWE", "edpr": "EDPR", "iberdrola": "Iberdrola", "sse": "SSE"}
MIN_AAR_TIL_NULSTILLING = 2
HYBRID_GBP = "XS2293681685"
UDSTEDELSE_NYE_AKTIER = pd.Timestamp("2025-10-31")  # Nye aktier fra emissionen er udstedt i oktober 2025.
# Kilde: note 4 i delårsrapporten for 9M 2026. Rente efter skat i USD og mia. kr. pr. +50 bp.
USA_RENTE = (0.0675, 0.0775)
USA_NEDSKRIVNING_50BP = {"Sunrise Wind": 1.3, "Revolution Wind": 0.4, "South Fork": 0.2, "Block Island": 0.0, "Onshore US": 0.3}


def sidste(df: pd.DataFrame, dato=CUTOFF) -> pd.Series:
    return df.loc[:dato].iloc[-1]


# 1. Risikofri rente


def risikofri() -> dict:
    aaa = pd.read_csv(RAA / "renter" / "ecb_aaa_spotrenter.csv", index_col=0, parse_dates=True)
    bund = pd.read_csv(RAA / "renter" / "bundesbank_nulkuponrenter.csv", index_col=0, parse_dates=True)
    kont = sidste(aaa)["10Y"] / 100
    return {
        "aaa_10y_kont": kont,
        "rf": float(np.expm1(kont)),
        "bund_10y": sidste(bund)["10Y"] / 100,
        "aaa_kurve": sidste(aaa) / 100,
    }


# 2. Markedsrisikopræmie


def french_maaned() -> pd.DataFrame:
    rækker = []
    for linje in (RAA / "mrp" / "french_europe_3_factors.csv").read_text().splitlines():
        dele = [d.strip() for d in linje.split(",")]
        if len(dele) == 5 and len(dele[0]) == 6 and dele[0].isdigit():
            rækker.append([pd.Period(dele[0], "M"), *map(float, dele[1:])])
        elif "Annual" in linje:
            break
    return pd.DataFrame(rækker, columns=["maaned", "mkt_rf", "smb", "hml", "rf"]).set_index("maaned") / 100


def markedsrisikopraemie() -> tuple[pd.DataFrame, float, pd.Series]:
    erp = pd.read_excel(RAA / "mrp" / "damodaran_implicit_erp_maaned_2026-11-26.xlsx", sheet_name="Last 12 months data")
    erp = erp.dropna(subset=["Date"]).set_index("Date")
    lande = pd.read_excel(
        RAA / "mrp" / "damodaran_landerisikopraemier_2026-11-26.xlsx", sheet_name="ERPs by country", header=None
    )
    danmark = lande[lande[0] == "Denmark"].iloc[0]
    french = french_maaned().loc[: pd.Period(CUTOFF, "M")]
    år = len(french) / 12
    geo = ((1 + french["mkt_rf"] + french["rf"]).prod() ** (1 / år)) / ((1 + french["rf"]).prod() ** (1 / år)) - 1
    fernandez = pd.read_csv(RAA / "mrp" / "fernandez.csv")
    fdk = fernandez[(fernandez["udgave"] == 2025) & (fernandez["land"] == "Danmark")].iloc[0]
    start = french.index[0].strftime("%Y")

    rækker = [
        ("Implicit", "Damodaran, S\\&P 500, 1. oktober 2026", erp.loc["2026-10-01", "ERP"]),
        ("Implicit", "Damodaran, modent marked og Danmark, januar 2026", danmark[4]),
        ("Historisk", f"French, Europa {start} til 2026, aritmetisk", french["mkt_rf"].mean() * 12),
        ("Historisk", f"French, Europa {start} til 2026, geometrisk", geo),
        ("Survey", "Fernandez m.fl. 2025, Danmark, gennemsnit", fdk["gennemsnit_pct"] / 100),
        ("Survey", "Fernandez m.fl. 2025, Danmark, median", fdk["median_pct"] / 100),
    ]
    df = pd.DataFrame(rækker, columns=["tilgang", "kilde", "mrp"])
    gennemsnit = df.groupby("tilgang", sort=False)["mrp"].mean()
    valgt = round(gennemsnit.mean() * 400) / 400
    print("Markedsrisikopræmie pr. tilgang:", gennemsnit.round(4).to_dict(), "valgt", valgt)
    return df, valgt, gennemsnit


# 3. Beta og gearing


def peer_gearing() -> pd.DataFrame:
    """Vægte i markedsværdi pr. balancedag. Hybrider holdes ude af nettogælden og vises for sig."""
    d = pd.read_csv(RAA / "peers" / "kapitalstruktur_aarsrapporter.csv", parse_dates=["balancedato"])
    h = d["hybridkapital_nominel"].fillna(0.0)
    # RWE trækker 50 pct. af gælds-hybriderne fra i nettogælden, som derfor rummer den anden halvdel.
    i_nettogæld = np.where((d["selskab"] == "rwe") & (d["balancedato"] >= "2019-12-31"), 0.5 * h, 0.0)
    # SSE's gælds-hybrider på 1 mia. GBP lå i nettogælden til de blev indfriet i juni 2022.
    i_nettogæld = np.where(d["regnskabsaar"].isin(["FY2020/21", "FY2021/22"]), 1000.0, i_nettogæld)
    D = d["nettogaeld"] - i_nettogæld
    V = D + h + d["markedsvaerdi_kontrol"]
    return pd.DataFrame(
        {
            "selskab": d["selskab"],
            "dato": d["balancedato"],
            "w_D": D / V,
            "w_H": h / V,
            "w_E": d["markedsvaerdi_kontrol"] / V,
        }
    )


def orsted_gearing() -> pd.DataFrame:
    """Ørsteds vægte i markedsværdi pr. kvartalsslut til og med 30. juni 2026."""
    nt = pd.read_csv(BEHANDLET / "orsted_noegletal.csv")
    kvartal = nt["periode"].str.fullmatch(r"Q[1-4] \d{4}")

    def kvartalsserie(navn: str) -> pd.Series:
        x = nt[(nt["ark"] == "Balance sheet highlights") & (nt["noegletal"] == navn) & kvartal]
        datoer = pd.PeriodIndex(
            x["periode"].str.replace(r"Q(\d) (\d{4})", r"\2Q\1", regex=True), freq="Q"
        ).end_time.normalize()
        return pd.Series(x["vaerdi"].to_numpy(), index=datoer).sort_index()

    nibd = kvartalsserie("Net interest-bearing debt")
    aktier = kvartalsserie("Number of shares in thousand, end of period") / 1000
    hyb = nt[(nt["ark"] == "Liabilities") & (nt["noegletal"] == "Hybrid capital")]
    hyb = pd.Series(hyb["vaerdi"].to_numpy(), index=pd.to_datetime(hyb["periode"])).sort_index()

    kurs = pd.read_csv(RAA / "kurser" / "nasdaq_orsted.csv", index_col=0, parse_dates=True)["luk"]
    kurs = kurs.where(kurs.index > SIDSTE_CUM_DAG, kurs * FAKTOR_NASDAQ)  # Tilbage til faktiske kurser.

    rækker = []
    for dato in nibd.index[(nibd.index >= "2016-12-31") & (nibd.index <= "2026-06-30")]:
        E = aktier.asof(dato) * kurs.asof(dato)
        if SIDSTE_CUM_DAG < dato < UDSTEDELSE_NYE_AKTIER:
            # Kursen er ex tegningsret, men de nye aktier og provenuet er ikke registreret endnu.
            nye = aktier.asof(dato) * NYE / 7
            E = (aktier.asof(dato) + nye) * kurs.asof(dato) - nye * TEGNINGSKURS
        D, H = nibd[dato], hyb.asof(dato)
        V = D + H + E
        rækker.append({"selskab": "orsted", "dato": dato, "w_D": D / V, "w_H": H / V, "w_E": E / V})
    return pd.DataFrame(rækker)


def aktivbetaer(beta_d: float, beta_h: float) -> pd.DataFrame:
    betaer = pd.read_csv(RESULTATER / "betaer.csv", index_col=[0, 1, 2, 3])
    gearing = pd.concat([peer_gearing(), orsted_gearing()])
    rækker = []
    for frekvens, periode in VINDUER:
        for selskab in ["orsted", *PEERS]:
            nøgle = (selskab, "msci", frekvens, periode)
            if nøgle not in betaer.index:
                continue
            b = betaer.loc[nøgle]
            g = gearing[
                (gearing["selskab"] == selskab) & (gearing["dato"] > VINDUE_FRA[periode]) & (gearing["dato"] <= CUTOFF)
            ]
            w = g[["w_D", "w_H", "w_E"]].mean()
            beta_a = w["w_E"] * b["beta"] + w["w_H"] * beta_h + w["w_D"] * beta_d
            rækker.append(
                {
                    "frekvens": frekvens,
                    "periode": periode,
                    "selskab": selskab,
                    "beta_e": b["beta"],
                    "se_e": b["se"],
                    "n_balancer": len(g),
                }
                | w.to_dict()
                | {"beta_a": beta_a, "se_a": w["w_E"] * b["se"]}
            )
    return pd.DataFrame(rækker).set_index(["frekvens", "periode", "selskab"])


def vasicek(aktiv: pd.DataFrame) -> pd.DataFrame:
    rækker = []
    for (frekvens, periode), gruppe in aktiv.groupby(level=["frekvens", "periode"]):
        peers = gruppe.drop(index="orsted", level="selskab")["beta_a"]
        o = gruppe.xs("orsted", level="selskab").iloc[0]
        prior, prior_var = peers.mean(), peers.var(ddof=1)
        præcision = 1 / o["se_a"] ** 2 + 1 / prior_var
        posterior = (o["beta_a"] / o["se_a"] ** 2 + prior / prior_var) / præcision
        rækker.append(
            {
                "frekvens": frekvens,
                "periode": periode,
                "peers_gns": prior,
                "peers_sd": np.sqrt(prior_var),
                "orsted": o["beta_a"],
                "orsted_se": o["se_a"],
                "vaegt_orsted": (1 / o["se_a"] ** 2) / præcision,
                "vasicek": posterior,
                "vasicek_se": np.sqrt(1 / præcision),
            }
        )
    return pd.DataFrame(rækker).set_index(["frekvens", "periode"])


# 4. og 5. Gæld og hybrid


def damodaran_spaend(rating: str) -> float:
    x = pd.read_excel(RAA / "mrp" / "damodaran_ratingspaend_2026-11-26.xls", header=None)
    return float(x[x[2] == rating].iloc[0, 3])


def kapitalomkostninger(rf: dict, mrp: float, beta_d: float, beta_h: float) -> tuple[dict, pd.DataFrame]:
    obl = pd.read_csv(RESULTATER / "obligationer_cutoff.csv", index_col=0)
    senior = obl[obl["type"] == "senior"]
    hældning, skæring = np.polyfit(senior["aar"], senior["z_spaend"], 1)
    z10 = skæring + hældning * 10
    hyb = obl[(obl["type"] == "hybrid") & (obl["aar"] >= MIN_AAR_TIL_NULSTILLING)]
    z_h = np.average(hyb["z_spaend"], weights=hyb["nominel_mio"])
    z_h_evig = np.average(hyb["z_spaend_evig"], weights=hyb["nominel_mio"])
    k = {
        "z_senior_10y": z10,
        "z_senior_haeldning_pr_aar": hældning,
        "k_d": float(np.expm1(rf["aaa_10y_kont"] + z10)),
        "k_d_laengste": float(senior.sort_values("aar")["rente"].iloc[-1]),
        "k_d_syntetisk": rf["rf"] + damodaran_spaend("Baa2/BBB"),
        "k_d_capm": rf["rf"] + beta_d * mrp,
        "z_hybrid": z_h,
        "z_hybrid_evig": z_h_evig,
        "k_h": float(np.expm1(rf["aaa_10y_kont"] + z_h)),
        "k_h_evig": float(np.expm1(rf["aaa_10y_kont"] + z_h_evig)),
        "k_h_syntetisk": rf["rf"] + damodaran_spaend("Ba1/BB+"),
        "k_h_capm": rf["rf"] + beta_h * mrp,
    }
    return k, obl


# 6. Vægte


def hybrid_markedsvaerdi(obl: pd.DataFrame) -> float:
    valuta = sidste(pd.read_csv(RAA / "kurser" / "ecb_valutakurser.csv", index_col=0, parse_dates=True))
    dkk_eur, dkk_gbp = valuta["DKK_per_EUR"], valuta["DKK_per_EUR"] / valuta["GBP_per_EUR"]
    hyb = obl[obl["type"] == "hybrid"]
    eur = (hyb["nominel_mio"] * hyb["dirty"] / 100).sum() * dkk_eur
    stam = pd.read_csv(ROD / "data" / "obligationer.csv", index_col=0).loc[HYBRID_GBP]
    kurs = pd.read_csv(RAA / "obligationskurser" / f"obl_{HYBRID_GBP}.csv", index_col=0, parse_dates=True)["luk"].loc[
        :CUTOFF
    ]
    forrige_kupon = pd.Timestamp("2026-02-18")
    dirty = kurs.iloc[-1] + stam["kupon_pct"] * (kurs.index[-1] - forrige_kupon).days / 365
    return float(eur + stam["nominel_mio"] * dirty / 100 * dkk_gbp)


def kapitalstrukturer(hybrid_mv: float, peers_gns: pd.Series) -> tuple[pd.DataFrame, dict]:
    nt = pd.read_csv(BEHANDLET / "orsted_noegletal.csv")

    def bs(navn: str, periode: str) -> float:
        return float(
            nt[(nt["ark"] == "Balance sheet highlights") & (nt["noegletal"] == navn) & (nt["periode"] == periode)][
                "vaerdi"
            ].iloc[0]
        )

    aktier = bs("Number of shares in thousand, end of period", "Q2 2026") / 1000
    kurs = sidste(pd.read_csv(RAA / "kurser" / "nasdaq_orsted.csv", index_col=0, parse_dates=True))["luk"]
    E = aktier * kurs
    nibd = bs("Net interest-bearing debt", "Q2 2026")
    adj = bs("Adjusted interest-bearing net debt3", "Q2 2026")
    ffo_ltm = bs("FFO1 / adjusted interest-bearing net debt3, 5", "Q2 2026") * adj
    ebitda = nt[(nt["ark"] == "Income statement highlights") & (nt["noegletal"] == "EBITDA")].set_index("periode")[
        "vaerdi"
    ]
    ebitda_ltm = ebitda[["Q3 2025", "Q4 2025", "Q1 2026", "Q2 2026"]].sum()
    konsensus = pd.read_csv(RAA / "konsensus" / "orsted_konsensus_2026-10-26.csv", index_col=0)
    ebitda_2027 = konsensus.loc["EBITDA incl. new partnership agrmts.", "2027e"]
    ffo_2027 = ebitda_2027 * ffo_ltm / ebitda_ltm
    nibd_maal = ffo_2027 / FFO_GRAENSE - (adj - nibd)

    info = {
        "aktiekurs": kurs,
        "aktier_mio": aktier,
        "E": E,
        "H_marked": hybrid_mv,
        "nibd_q2": nibd,
        "adj_nibd_q2": adj,
        "ffo_ltm": ffo_ltm,
        "ebitda_ltm": ebitda_ltm,
        "ebitda_2027e": ebitda_2027,
        "ffo_2027e": ffo_2027,
        "nibd_maal": nibd_maal,
    }

    def vægte(D: float) -> dict:
        V = D + hybrid_mv + E
        return {"D": D, "H": hybrid_mv, "E": E, "w_D": D / V, "w_H": hybrid_mv / V, "w_E": E / V}

    strukturer = pd.DataFrame(
        {
            "faktisk": vægte(nibd),
            "maal": vægte(nibd_maal),
            "peers": {"w_D": peers_gns["w_D"], "w_H": peers_gns["w_H"], "w_E": peers_gns["w_E"]},
        }
    ).T
    return strukturer, info


def wacc(
    beta_a: float, w: pd.Series, rf: float, mrp: float, k: dict, beta_d: float, beta_h: float, k_e: float | None = None
) -> dict:
    beta_e = (beta_a - w["w_H"] * beta_h - w["w_D"] * beta_d) / w["w_E"]
    k_e = rf + beta_e * mrp if k_e is None else k_e
    efter = w["w_E"] * k_e + w["w_H"] * k["k_h"] * (1 - SKAT) + w["w_D"] * k["k_d"] * (1 - SKAT)
    før = w["w_E"] * k_e + w["w_H"] * k["k_h"] + w["w_D"] * k["k_d"]
    return {"beta_e": beta_e, "k_e": k_e, "wacc": efter, "wacc_foer_skat": før}


def mia(x: float) -> str:
    return tal(x / 1000, 1)


def usd(wacc_eur: float, rf_eur: float, rf_usd: float) -> float:
    return (1 + wacc_eur) * (1 + rf_usd) / (1 + rf_eur) - 1


# Tabeller


def tabeller(mrp_df, mrp, aktiv, vas, k, strukturer, scenarier, følsomhed, rf, beta_d, beta_h) -> None:
    gem_tabel(
        "mrp",
        ["Tilgang", "Kilde", "MRP, pct."],
        [[r.tilgang, r.kilde, tal(r.mrp, 2, True)] for r in mrp_df.itertuples()]
        + [["--midrule--"], ["Valgt", "Gennemsnit af de tre tilgange, rundet", tal(mrp, 2, True)]],
        "llr",
    )

    rækker = []
    for (frekvens, periode), gruppe in aktiv.groupby(level=["frekvens", "periode"], sort=False):
        etiket = {"seneste_2_aar": "2 år", "seneste_5_aar": "5 år", "efter_emission": "Efter emission"}[periode]
        frekvensnavn = {"ugentlig": "ugentlige", "maanedlig": "månedlige"}[frekvens]
        rækker.append([f"\\multicolumn{{7}}{{@{{}}l}}{{\\textit{{{etiket}, {frekvensnavn} afkast}}}}"])
        for selskab, r in gruppe.droplevel(["frekvens", "periode"]).iterrows():
            rækker.append(
                [
                    NAVNE[selskab],
                    tal(r.beta_e),
                    tal(r.se_e),
                    tal(r.w_D, 0, True),
                    tal(r.w_H, 0, True),
                    tal(r.beta_a),
                    tal(r.se_a),
                ]
            )
        v = vas.loc[(frekvens, periode)]
        rækker.append(["Peers, gennemsnit", "", "", "", "", tal(v.peers_gns), tal(v.peers_sd)])
        rækker.append(["Ørsted, Vasicek", "", "", "", "", tal(v.vasicek), tal(v.vasicek_se)])
    gem_tabel(
        "aktivbeta", ["", "$\\beta_E$", "s.e.", "$D/V$, pct.", "$H/V$, pct.", "$\\beta_A$", "s.e."], rækker, "lrrrrrr"
    )

    gem_tabel(
        "kapitalomkostninger",
        ["Komponent", "Mål", "Pct."],
        [
            ["Risikofri rente", "AAA 10 år, årlig forrentning", tal(rf["rf"], 2, True)],
            ["", "Tysk nulkuponrente 10 år", tal(rf["bund_10y"], 2, True)],
            ["--midrule--"],
            ["Seniorgæld", "10 år, Z-spænd fra kurve", tal(k["k_d"], 2, True)],
            ["", "Længste obligation, 2035", tal(k["k_d_laengste"], 2, True)],
            ["", "Ratingspænd Baa2/BBB, Damodaran", tal(k["k_d_syntetisk"], 2, True)],
            ["", f"Forventet afkast, $\\beta_D = {tal(beta_d)}$", tal(k["k_d_capm"], 2, True)],
            ["--midrule--"],
            ["Hybrid", "Z-spænd til nulstilling", tal(k["k_h"], 2, True)],
            ["", "Z-spænd uden indfrielse", tal(k["k_h_evig"], 2, True)],
            ["", "Ratingspænd Ba1/BB+, Damodaran", tal(k["k_h_syntetisk"], 2, True)],
            ["", f"Forventet afkast, $\\beta_H = {tal(beta_h)}$", tal(k["k_h_capm"], 2, True)],
        ],
        "llr",
    )

    navne = {"faktisk": "Faktisk, 30. juni 2026", "maal": "Mål, FFO/justeret nettogæld 30 pct.", "peers": "Peers, 5 år"}
    rækker = []
    for s, r in scenarier.iterrows():
        w = strukturer.loc[s]
        rækker.append(
            [
                navne[s],
                tal(w.w_D, 1, True),
                tal(w.w_H, 1, True),
                tal(w.w_E, 1, True),
                tal(r.beta_e),
                tal(r.k_e, 2, True),
                tal(r.wacc, 2, True),
                tal(r.wacc_usd, 2, True),
            ]
        )
    gem_tabel(
        "wacc",
        ["Kapitalstruktur", "$D/V$", "$H/V$", "$E/V$", "$\\beta_E$", "$k_E$", "WACC", "WACC i USD"],
        rækker,
        "lrrrrrrr",
    )

    gem_tabel(
        "wacc_foelsomhed",
        ["$\\beta_A$ \\textbackslash{} MRP", *[tal(m, 2, True) for m in følsomhed.columns]],
        [[tal(b), *[tal(v, 2, True) for v in række]] for b, række in følsomhed.iterrows()],
        "l" + "r" * len(følsomhed.columns),
    )


def main() -> None:
    rf = risikofri()
    mrp_df, mrp, mrp_tilgange = markedsrisikopraemie()
    gem(mrp_df.set_index("kilde"), RESULTATER / "mrp.csv")

    obl_beta = pd.read_csv(RESULTATER / "obligationsbetaer.csv", index_col=[0, 1])
    beta_d = obl_beta.loc[("senior", "seneste_5_aar"), "beta_dimson"]
    beta_h = obl_beta.loc[("hybrid", "seneste_5_aar"), "beta_dimson"]

    aktiv = aktivbetaer(beta_d, beta_h)
    gem(aktiv, RESULTATER / "aktivbetaer.csv")
    vas = vasicek(aktiv)
    gem(vas, RESULTATER / "aktivbeta_vasicek.csv")
    beta_a = vas.loc[HOVEDVINDUE, "vasicek"]

    k, obl = kapitalomkostninger(rf, mrp, beta_d, beta_h)
    peers_gns = aktiv.xs(HOVEDVINDUE, level=["frekvens", "periode"]).drop(index="orsted")[["w_D", "w_H", "w_E"]].mean()
    strukturer, info = kapitalstrukturer(hybrid_markedsvaerdi(obl), peers_gns)
    gem(strukturer, RESULTATER / "kapitalstrukturer.csv")

    erp = pd.read_excel(RAA / "mrp" / "damodaran_implicit_erp_maaned_2026-11-26.xlsx", sheet_name="Last 12 months data")
    rf_usd = float(erp.set_index("Date").loc["2026-10-01", "10-year US Treasury"])
    scenarier = pd.DataFrame(
        {s: wacc(beta_a, strukturer.loc[s], rf["rf"], mrp, k, beta_d, beta_h) for s in strukturer.index}
    ).T
    scenarier["wacc_usd"] = [usd(x, rf["rf"], rf_usd) for x in scenarier["wacc"]]
    gem(scenarier, RESULTATER / "wacc_scenarier.csv")

    mål = strukturer.loc["maal"]
    betaer_grid = [0.45, 0.55, 0.65, 0.75, 0.85]
    mrp_grid = [0.04, 0.045, 0.05, 0.055, 0.06]
    følsomhed = pd.DataFrame(
        {m: [wacc(b, mål, rf["rf"], m, k, beta_d, beta_h)["wacc"] for b in betaer_grid] for m in mrp_grid},
        index=betaer_grid,
    )
    gem(følsomhed, RESULTATER / "wacc_foelsomhed.csv")

    oversigt = (
        {
            "rf": rf["rf"],
            "aaa_10y_kont": rf["aaa_10y_kont"],
            "rf_usd_10y": rf_usd,
            "mrp": mrp,
            "skat": SKAT,
            "beta_d": beta_d,
            "beta_h": beta_h,
            "beta_a": beta_a,
        }
        | k
        | info
        | {f"{s}_{c}": v for s, r in scenarier.iterrows() for c, v in r.items()}
    )
    gem(pd.Series(oversigt, name="vaerdi").rename_axis("noegle").to_frame(), RESULTATER / "wacc.csv")

    tabeller(mrp_df, mrp, aktiv, vas, k, strukturer, scenarier, følsomhed, rf, beta_d, beta_h)

    v = vas.loc[HOVEDVINDUE]
    makroer = {
        "rf": tal(rf["rf"], 2, True),
        "rfKont": tal(rf["aaa_10y_kont"], 2, True),
        "rfBund": tal(rf["bund_10y"], 2, True),
        "rfUsd": tal(rf_usd, 2, True),
        "skat": tal(SKAT, 0, True),
        "mrp": tal(mrp, 2, True),
        "mrpImplicit": tal(mrp_tilgange["Implicit"], 2, True),
        "mrpHistorisk": tal(mrp_tilgange["Historisk"], 2, True),
        "mrpSurvey": tal(mrp_tilgange["Survey"], 2, True),
        "betaD": tal(beta_d),
        "betaH": tal(beta_h),
        "betaA": tal(beta_a),
        "betaAse": tal(v["vasicek_se"]),
        "betaApeers": tal(v["peers_gns"]),
        "betaApeersSd": tal(v["peers_sd"]),
        "betaAorsted": tal(v["orsted"]),
        "betaAorstedSe": tal(v["orsted_se"]),
        "vaegtOrsted": tal(v["vaegt_orsted"], 0, True),
        "kd": tal(k["k_d"], 2, True),
        "zSeniorTi": tal(k["z_senior_10y"] * 1e4, 0),
        "zSeniorHaeldning": tal(k["z_senior_haeldning_pr_aar"] * 1e4, 1),
        "kdLaengste": tal(k["k_d_laengste"], 2, True),
        "kdSyntetisk": tal(k["k_d_syntetisk"], 2, True),
        "kdCapm": tal(k["k_d_capm"], 2, True),
        "kh": tal(k["k_h"], 2, True),
        "khEvig": tal(k["k_h_evig"], 2, True),
        "zHybrid": tal(k["z_hybrid"] * 1e4, 0),
        "zHybridEvig": tal(k["z_hybrid_evig"] * 1e4, 0),
        "khSyntetisk": tal(k["k_h_syntetisk"], 2, True),
        "khCapm": tal(k["k_h_capm"], 2, True),
        "aktiekurs": tal(info["aktiekurs"], 2),
        "Emarked": mia(info["E"]),
        "Hmarked": mia(info["H_marked"]),
        "nibd": mia(info["nibd_q2"]),
        "adjNibd": mia(info["adj_nibd_q2"]),
        "ffoLtm": mia(info["ffo_ltm"]),
        "ebitdaLtm": mia(info["ebitda_ltm"]),
        "ebitdaNegen": mia(info["ebitda_2027e"]),
        "ffoNegen": mia(info["ffo_2027e"]),
        "nibdMaal": mia(info["nibd_maal"]),
        "ffoGraense": tal(FFO_GRAENSE, 0, True),
    }
    for s, navn in [("faktisk", "Faktisk"), ("maal", "Maal"), ("peers", "Peers")]:
        w, r = strukturer.loc[s], scenarier.loc[s]
        makroer |= {
            f"wD{navn}": tal(w["w_D"], 1, True),
            f"wH{navn}": tal(w["w_H"], 1, True),
            f"wE{navn}": tal(w["w_E"], 1, True),
            f"betaE{navn}": tal(r["beta_e"]),
            f"kE{navn}": tal(r["k_e"], 2, True),
            f"wacc{navn}": tal(r["wacc"], 2, True),
            f"waccFoerSkat{navn}": tal(r["wacc_foer_skat"], 2, True),
            f"waccUsd{navn}": tal(r["wacc_usd"], 2, True),
        }
    makroer["khHalvt"] = tal(0.5 * k["k_d"] + 0.5 * scenarier.loc["maal", "k_e"], 2, True)
    makroer["adjNibdMaal"] = mia(info["ffo_2027e"] / FFO_GRAENSE)
    makroer["waccBetaLav"] = tal(følsomhed.loc[0.55, 0.05], 2, True)
    makroer["waccBetaHoej"] = tal(følsomhed.loc[0.75, 0.05], 2, True)
    makroer["waccLav"] = tal(følsomhed.loc[0.55, 0.045], 2, True)
    makroer["waccHoej"] = tal(følsomhed.loc[0.75, 0.055], 2, True)

    wacc_usd = scenarier.loc["maal", "wacc_usd"]
    pr_50bp = sum(USA_NEDSKRIVNING_50BP.values())
    makroer |= {
        "usaRenteLav": tal(USA_RENTE[0], 2, True),
        "usaRenteHoej": tal(USA_RENTE[1], 2, True),
        "usaGabLav": tal(wacc_usd - USA_RENTE[1], 1, True),
        "usaGabHoej": tal(wacc_usd - USA_RENTE[0], 1, True),
        "usaNedskrivningPrHalv": tal(pr_50bp, 1),
        "usaEkstraNedskrivning": tal((wacc_usd - np.mean(USA_RENTE)) / 0.005 * pr_50bp, 0),
    }
    gem_makroer("tal_wacc", makroer)

    pd.set_option("display.width", 200)
    print(aktiv.round(3).to_string())
    print(vas.round(3).to_string())
    print(pd.Series(k).round(4).to_string())
    print(pd.Series(info).round(1).to_string())
    print(strukturer.round(3).to_string())
    print(scenarier.round(4).to_string())
    print(følsomhed.round(4).to_string())


if __name__ == "__main__":
    main()
