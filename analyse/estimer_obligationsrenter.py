"""Beregner effektive renter, kreditspænd og betaer for Ørsteds EUR-obligationer.

Kurserne er Börse Frankfurts lukkekurser i procent af pålydende (clean). Påløbne renter
beregnes med Actual/Actual (ICMA) og årlige kuponer, som i obligationsvilkårene. Kupondatoen
er forfaldsdagen for seniorobligationer og den første nulstillingsdag for hybrider.

For hybriderne beregnes to renter:
- rente til første nulstilling, hvor obligationen antages indfriet til pari på nulstillingsdagen.
- rente uden indfrielse, hvor kuponen efter nulstilling er 5-årig swaprente plus margin med
  step-ups, og swaprenten holdes på niveauet på kursdagen. Obligationen løber evigt.

Z-spændet er det konstante tillæg til ECB's AAA-nulkuponkurve, der prissætter pengestrømmene.
I-spændet er renten minus swaprenten med samme løbetid og findes kun fra maj 2026.

Betaerne for gæld og hybrider er OLS-estimater af ugentlige merafkast på MSCI Europe for en
ligevægtet portefølje. Dimson-betaen lægger en uges forsinket markedsafkast til, fordi kurserne
ofte er market maker-kurser, der kan halte efter.

Kør: uv run analyse/estimer_obligationsrenter.py
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import brentq

from faelles import BEHANDLET, CUTOFF, FIGURER, RAA, RESULTATER, ROD, dansk_akse, gem, gem_tabel, tal

AAR = 365.25
HORISONT_AAR = 300
AAA_LOEBETIDER = {
    "3M": 0.25,
    "6M": 0.5,
    "1Y": 1,
    "2Y": 2,
    "3Y": 3,
    "4Y": 4,
    "5Y": 5,
    "7Y": 7,
    "10Y": 10,
    "15Y": 15,
    "20Y": 20,
    "30Y": 30,
}


def læs_obligationer() -> pd.DataFrame:
    datoer = ["udstedt", "forfald", "foerste_call", "foerste_nulstilling", "step_up_1_dato", "step_up_2_dato"]
    obl = pd.read_csv(ROD / "data" / "obligationer.csv", parse_dates=datoer)
    return obl[obl["valuta"] == "EUR"].set_index("isin")


def kurser(isin: str) -> pd.Series:
    sti = RAA / "obligationskurser" / f"obl_{isin}.csv"
    if not sti.exists():
        return pd.Series(dtype=float)
    return pd.read_csv(sti, index_col=0, parse_dates=True)["luk"].loc[:CUTOFF].dropna()


def kupondatoer(o: pd.Series, slut: pd.Timestamp) -> pd.DatetimeIndex:
    anker = o["forfald"] if o["type"] == "senior" else o["foerste_nulstilling"]
    datoer = pd.date_range(o["udstedt"] - pd.DateOffset(years=1), slut, freq=pd.DateOffset(years=1))
    datoer = pd.DatetimeIndex([d.replace(month=anker.month, day=anker.day) for d in datoer])
    return datoer[datoer <= slut]


def påløbne(o: pd.Series, dato: pd.Timestamp) -> float:
    datoer = kupondatoer(o, dato + pd.DateOffset(years=2))
    forrige, næste = datoer[datoer <= dato].max(), datoer[datoer > dato].min()
    if forrige < o["udstedt"]:
        forrige = o["udstedt"]
    return o["kupon_pct"] * (dato - forrige).days / (næste - forrige).days


def pengestrømme(o: pd.Series, dato: pd.Timestamp, scenarie: str, swap5: float | None = None) -> pd.Series:
    """Pengestrømme efter dato pr. 100 pålydende. Scenarie: 'forfald', 'nulstilling' eller 'evig'."""
    if scenarie == "forfald":
        datoer = kupondatoer(o, o["forfald"])
        datoer = datoer[datoer > dato]
        cf = pd.Series(o["kupon_pct"], index=datoer)
        cf.iloc[-1] += 100
        return cf
    if scenarie == "nulstilling":
        datoer = kupondatoer(o, o["foerste_nulstilling"])
        cf = pd.Series(o["kupon_pct"], index=datoer[datoer > dato])
        cf.iloc[-1] += 100
        return cf
    datoer = kupondatoer(o, dato + pd.DateOffset(years=HORISONT_AAR))
    datoer = datoer[datoer > dato]
    rente = []
    for d in datoer:
        start = d - pd.DateOffset(years=1)
        if start < o["foerste_nulstilling"]:
            rente.append(o["kupon_pct"])
        elif start < o["step_up_1_dato"]:
            rente.append(swap5 + o["margin_foerste_nulstilling_bp"] / 100)
        elif start < o["step_up_2_dato"]:
            rente.append(swap5 + o["margin_efter_step_up_1_bp"] / 100)
        else:
            rente.append(swap5 + o["margin_efter_step_up_2_bp"] / 100)
    return pd.Series(rente, index=datoer)


def tid(cf: pd.Series, dato: pd.Timestamp) -> np.ndarray:
    return (cf.index - dato).days.to_numpy() / AAR


def effektiv_rente(cf: pd.Series, dato: pd.Timestamp, dirty: float) -> float:
    t, beløb = tid(cf, dato), cf.to_numpy()
    return brentq(lambda y: (beløb / (1 + y) ** t).sum() - dirty, -0.5, 2.0)


def varighed(cf: pd.Series, dato: pd.Timestamp, y: float) -> float:
    t, beløb = tid(cf, dato), cf.to_numpy()
    nv = beløb / (1 + y) ** t
    return float((t * nv).sum() / nv.sum() / (1 + y))


def aaa_kurve(aaa: pd.DataFrame, dato: pd.Timestamp):
    række = aaa.loc[:dato].iloc[-1]
    x = np.array(list(AAA_LOEBETIDER.values()))
    r = række[list(AAA_LOEBETIDER)].to_numpy() / 100
    return lambda t: np.interp(t, x, r)


def z_spænd(cf: pd.Series, dato: pd.Timestamp, dirty: float, kurve) -> float:
    t, beløb = tid(cf, dato), cf.to_numpy()
    r = kurve(t)
    return brentq(lambda z: (beløb * np.exp(-(r + z) * t)).sum() - dirty, -0.5, 1.0)


def swapkurve() -> pd.DataFrame:
    df = pd.read_csv(RAA / "swap" / "swaprenter_raiffeisen.csv")
    df["dato"] = pd.to_datetime(df["tidspunkt_utc"]).dt.tz_localize(None).dt.normalize()
    df["aar"] = df["serie"].str.extract(r"(\d+) (?:Jahr|YRS)", expand=False).astype(int)
    return df.pivot_table(index="dato", columns="aar", values="rente_pct").sort_index()


def swaprente(swap: pd.DataFrame, dato: pd.Timestamp, aar: float) -> float:
    række = swap.loc[:dato].iloc[-1]
    return float(np.interp(aar, række.index.to_numpy(dtype=float), række.to_numpy()))


def nøgletal(o: pd.Series, dato: pd.Timestamp, kurs: float, aaa: pd.DataFrame, swap5: float) -> dict:
    dirty = kurs + påløbne(o, dato)
    kurve = aaa_kurve(aaa, dato)
    scenarie = "forfald" if o["type"] == "senior" else "nulstilling"
    cf = pengestrømme(o, dato, scenarie)
    y = effektiv_rente(cf, dato, dirty)
    ud = {
        "kurs": kurs,
        "dirty": dirty,
        "aar": tid(cf, dato)[-1],
        "rente": y,
        "varighed": varighed(cf, dato, y),
        "z_spaend": z_spænd(cf, dato, dirty, kurve),
    }
    if o["type"] == "hybrid":
        cf_evig = pengestrømme(o, dato, "evig", swap5)
        ud["rente_evig"] = effektiv_rente(cf_evig, dato, dirty)
        ud["z_spaend_evig"] = z_spænd(cf_evig, dato, dirty, kurve)
        ud["kupon_efter_nulstilling"] = cf_evig[cf_evig.index > o["foerste_nulstilling"]].iloc[1]
    return ud


def tværsnit(obl: pd.DataFrame, aaa: pd.DataFrame, swap: pd.DataFrame) -> pd.DataFrame:
    dato = pd.Timestamp(CUTOFF)
    swap5 = swaprente(swap, dato, 5)
    rækker = {}
    for isin, o in obl.iterrows():
        p = kurser(isin)
        if p.empty:
            continue
        r = nøgletal(o, p.index[-1], p.iloc[-1], aaa, swap5)
        r["i_spaend"] = r["rente"] - swaprente(swap, dato, r["aar"]) / 100
        rækker[isin] = {
            "type": o["type"],
            "kupon_pct": o["kupon_pct"],
            "nominel_mio": o["nominel_mio"],
            "kursdato": p.index[-1].date(),
        } | r
    df = pd.DataFrame(rækker).T
    df.index.name = "isin"
    return df.sort_values(["type", "aar"], ascending=[False, True])


def tidsserier(obl: pd.DataFrame, aaa: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Ugentlige (onsdag) Z-spænd, totalafkast og clean-kurser for hver obligation."""
    spænd, afkast, rene = {}, {}, {}
    for isin, o in obl.iterrows():
        p = kurser(isin).loc[o["udstedt"] :]
        if p.empty:
            continue
        uge = p.resample("W-WED").last().dropna()
        rene[isin] = uge
        dirty = pd.Series({d: k + påløbne(o, d) for d, k in uge.items()})
        scenarie = "forfald" if o["type"] == "senior" else "nulstilling"
        z = {}
        for d, k in dirty.items():
            if scenarie == "nulstilling" and d >= o["foerste_nulstilling"]:
                continue
            z[d] = z_spænd(pengestrømme(o, d, scenarie), d, k, aaa_kurve(aaa, d))
        spænd[isin] = pd.Series(z)
        kupon = pd.Series(0.0, index=dirty.index)
        for kd in kupondatoer(o, dirty.index.max()):
            efter = dirty.index[dirty.index >= kd]
            if kd > o["udstedt"] and len(efter):
                kupon[efter[0]] += o["kupon_pct"]
        afkast[isin] = ((dirty + kupon) / dirty.shift(1) - 1).iloc[1:]
    return pd.DataFrame(spænd).sort_index(), pd.DataFrame(afkast).sort_index(), pd.DataFrame(rene).sort_index()


def obligationsbetaer(afkast: pd.DataFrame, rene: pd.DataFrame, obl: pd.DataFrame) -> pd.DataFrame:
    marked = pd.read_csv(BEHANDLET / "afkast_ugentlig_eur.csv", index_col=0, parse_dates=True)
    rækker = []
    for type_ in ["senior", "hybrid"]:
        isins = [i for i in afkast if obl.loc[i, "type"] == type_]
        portefølje = afkast[isins].mean(axis=1, skipna=True)
        uændret = rene[isins].diff().eq(0).where(rene[isins].diff().notna())
        data = pd.DataFrame(
            {
                "y": portefølje - marked["rf"],
                "x": marked["msci_europe_gr"] - marked["rf"],
            }
        ).dropna()
        data["x_lag"] = data["x"].shift(1)
        data = data.dropna()
        for periode, fra in [
            ("hele", data.index.min()),
            ("seneste_5_aar", "2021-10-01"),
            ("seneste_2_aar", "2024-10-01"),
        ]:
            d = data.loc[fra:]
            enkel = sm.OLS(d["y"], sm.add_constant(d[["x"]])).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
            dimson = sm.OLS(d["y"], sm.add_constant(d[["x", "x_lag"]])).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
            sum_beta = dimson.params["x"] + dimson.params["x_lag"]
            se_sum = np.sqrt(dimson.cov_params().loc[["x", "x_lag"], ["x", "x_lag"]].to_numpy().sum())
            rækker.append(
                {
                    "type": type_,
                    "periode": periode,
                    "fra": d.index.min().date(),
                    "n": int(enkel.nobs),
                    "beta": enkel.params["x"],
                    "se": enkel.bse["x"],
                    "r2": enkel.rsquared,
                    "beta_dimson": sum_beta,
                    "se_dimson": se_sum,
                    "andel_uaendrede_kurser": float(uændret.loc[d.index].stack().mean()),
                }
            )
    return pd.DataFrame(rækker).set_index(["type", "periode"])


def figur_spænd(spænd: pd.DataFrame, obl: pd.DataFrame) -> None:
    senior = spænd[[i for i in spænd if obl.loc[i, "type"] == "senior"]].mean(axis=1)
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    ax.plot(senior.index, senior * 1e4, label="Senior, gennemsnit", lw=1.4, color="black")
    for isin in [i for i in spænd if obl.loc[i, "type"] == "hybrid"]:
        o = obl.loc[isin]
        kupon = f"{o['kupon_pct']:.3f}".rstrip("0").replace(".", ",")
        navn = f"Hybrid {kupon} pct., nulstilling {o['foerste_nulstilling'].year}"
        ax.plot(spænd.index, spænd[isin] * 1e4, label=navn, lw=1.0)
    ax.set_ylabel("Z-spænd over AAA-kurven, bp")
    ax.set_ylim(0, None)
    dansk_akse(ax)
    ax.legend(frameon=False, fontsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    FIGURER.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURER / "kreditspaend.pdf")
    plt.close(fig)


def tabeller(snit: pd.DataFrame, obl: pd.DataFrame, betaer: pd.DataFrame) -> None:
    rækker = []
    for type_ in ["senior", "hybrid"]:
        if type_ == "hybrid":
            rækker.append(["--midrule--"])
        for isin, r in snit[snit["type"] == type_].iterrows():
            o = obl.loc[isin]
            slut = o["forfald"] if type_ == "senior" else o["foerste_nulstilling"]
            rækker.append(
                [
                    isin,
                    type_.capitalize(),
                    tal(r["kupon_pct"], 3),
                    slut.strftime("%Y"),
                    tal(r["kurs"]),
                    tal(r["rente"], 2, True),
                    tal(r["z_spaend"] * 1e4, 0),
                    tal(r["i_spaend"] * 1e4, 0),
                    tal(r.get("rente_evig"), 2, True),
                    tal(r.get("z_spaend_evig") * 1e4, 0) if type_ == "hybrid" else "--",
                ]
            )
    hoved = [
        "",
        "",
        "",
        "",
        "",
        "\\multicolumn{3}{c}{Til forfald eller nulstilling}",
        "\\multicolumn{2}{c}{Uden indfrielse}",
    ]
    underhoved = ["ISIN", "Type", "Kupon", "Udløb", "Kurs", "Rente", "Z-spænd", "I-spænd", "Rente", "Z-spænd"]
    gem_tabel("obligationer", hoved, [underhoved, ["--midrule--"], *rækker], "llrrrrrrrr")

    navne = {"hele": "Hele perioden", "seneste_5_aar": "Seneste 5 år", "seneste_2_aar": "Seneste 2 år"}
    rækker = []
    for periode, navn in navne.items():
        s, h = betaer.loc[("senior", periode)], betaer.loc[("hybrid", periode)]
        rækker.append(
            [
                navn,
                tal(s["beta"]),
                f"({tal(s['se'])})",
                tal(s["beta_dimson"]),
                f"({tal(s['se_dimson'])})",
                tal(h["beta"]),
                f"({tal(h['se'])})",
                tal(h["beta_dimson"]),
                f"({tal(h['se_dimson'])})",
            ]
        )
    gem_tabel(
        "obligationsbetaer",
        ["", "\\multicolumn{4}{c}{Senior}", "\\multicolumn{4}{c}{Hybrid}"],
        [["", "OLS", "", "Dimson", "", "OLS", "", "Dimson", ""], ["--midrule--"], *rækker],
        "lrlrlrlrl",
    )


def main() -> None:
    obl = læs_obligationer()
    aaa = pd.read_csv(RAA / "renter" / "ecb_aaa_spotrenter.csv", index_col=0, parse_dates=True)
    swap = swapkurve()

    snit = tværsnit(obl, aaa, swap)
    gem(snit, RESULTATER / "obligationer_cutoff.csv")

    spænd, afkast, rene = tidsserier(obl, aaa)
    gem(spænd, RESULTATER / "z_spaend_ugentlig.csv")
    gem(afkast, RESULTATER / "obligationsafkast_ugentlig.csv")
    figur_spænd(spænd.loc["2020":], obl)

    betaer = obligationsbetaer(afkast, rene, obl)
    gem(betaer, RESULTATER / "obligationsbetaer.csv")
    tabeller(snit, obl, betaer)

    pd.set_option("display.width", 200)
    print(
        snit.drop(columns=["kursdato"])
        .astype({c: float for c in snit.columns if c not in ("type", "kursdato")})
        .round(4)
        .to_string()
    )
    print(betaer.round(3).to_string())


if __name__ == "__main__":
    main()
