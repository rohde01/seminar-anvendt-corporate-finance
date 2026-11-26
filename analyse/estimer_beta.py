"""Estimerer Ørsteds og peers' egenkapitalbetaer og tester for strukturelle brud.

Betaerne er OLS-estimater af merafkast på markedets merafkast med Newey-West-standardfejl.
Markedet er MSCI Europe gross return i EUR og OMX Copenhagen GI i DKK. Kronen er bundet til
euroen, så valutaen betyder næsten intet for Ørsted.

Bruddene testes med en Chow-test i to økonomisk begrundede datoer og med Andrews' sup-F-test,
hvor bruddatoen er ukendt. Sup-F-testens kritiske værdier simuleres ud fra dens asymptotiske
fordeling, så der ikke skal slås op i Andrews' tabel.

Kør: uv run analyse/estimer_beta.py
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from faelles import BEHANDLET, CUTOFF, FIGURER, RESULTATER, dansk_akse, gem, gem_makroer, gem_tabel, tal

SELSKABER = ["orsted", "rwe", "edpr", "iberdrola", "sse"]
NAVNE = {"orsted": "Ørsted", "rwe": "RWE", "edpr": "EDPR", "iberdrola": "Iberdrola", "sse": "SSE"}
MARKEDER = {"msci": ("eur", "msci_europe_gr"), "omxcgi": ("lokal_valuta", "omxcgi")}

# Brud: Ørsted advarer om nedskrivninger i USA og opgiver senere Ocean Wind, og fortegningsemissionen annonceres.
BRUD = {"usa_krise": pd.Timestamp("2023-08-29"), "emission": pd.Timestamp("2025-08-11")}

PERIODER = {
    "hele": ("2016-06-01", CUTOFF),
    "2016_2023": ("2016-06-01", "2023-08-29"),
    "krise": ("2023-08-30", "2025-08-10"),
    "efter_emission": ("2025-08-11", CUTOFF),
    "seneste_2_aar": ("2024-10-01", CUTOFF),
    "seneste_5_aar": ("2021-10-01", CUTOFF),
}
LAGS = {"ugentlig": 4, "maanedlig": 3}
PR_AAR = {"ugentlig": 52, "maanedlig": 12}
ROLLENDE = {"ugentlig": 104, "maanedlig": 60}
TRIM = 0.15
MAANEDER = [
    "januar",
    "februar",
    "marts",
    "april",
    "maj",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "december",
]


def afkast(frekvens: str, valuta: str) -> pd.DataFrame:
    df = pd.read_csv(BEHANDLET / f"afkast_{frekvens}_{valuta}.csv", index_col=0, parse_dates=True)
    return df.loc[:CUTOFF]


def merafkast(frekvens: str, marked: str, selskab: str) -> pd.DataFrame:
    valuta, indeks = MARKEDER[marked]
    df = afkast(frekvens, valuta)
    return pd.DataFrame({"y": df[selskab] - df["rf"], "x": df[indeks] - df["rf"]}).dropna()


def ols(data: pd.DataFrame, frekvens: str) -> dict:
    model = sm.OLS(data["y"], sm.add_constant(data["x"])).fit(cov_type="HAC", cov_kwds={"maxlags": LAGS[frekvens]})
    beta, se = model.params["x"], model.bse["x"]
    pr_aar = PR_AAR[frekvens]
    return {
        "beta": beta,
        "se": se,
        "ki_lav": beta - 1.96 * se,
        "ki_hoej": beta + 1.96 * se,
        "alfa_aarlig": model.params["const"] * pr_aar,
        "vol_aarlig": data["y"].std() * np.sqrt(pr_aar),
        "idio_vol_aarlig": model.resid.std() * np.sqrt(pr_aar),
        "r2": model.rsquared,
        "n": int(model.nobs),
        "fra": data.index.min().date(),
        "til": data.index.max().date(),
    }


def blume(beta: float) -> float:
    return 2 / 3 * beta + 1 / 3


def chow(data: pd.DataFrame, brud: pd.Timestamp, lags: int) -> dict:
    """Klassisk Chow-F samt en Wald-test med HAC-kovarians, der tåler heteroskedasticitet."""
    efter = (data.index >= brud).astype(float)
    X = sm.add_constant(data[["x"]]).assign(d=efter, dx=efter * data["x"])
    fuld = sm.OLS(data["y"], X).fit()
    begrænset = sm.OLS(data["y"], X[["const", "x"]]).fit()
    k, n = 2, len(data)
    f = ((begrænset.ssr - fuld.ssr) / k) / (fuld.ssr / (n - 2 * k))
    robust = sm.OLS(data["y"], X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    wald = robust.wald_test("d = 0, dx = 0", scalar=True)
    return {
        "brud": brud.date(),
        "beta_foer": fuld.params["x"],
        "beta_efter": fuld.params["x"] + fuld.params["dx"],
        "chow_f": f,
        "chow_p": stats.f.sf(f, k, n - 2 * k),
        "hac_wald_chi2": float(wald.statistic),
        "hac_wald_p": float(wald.pvalue),
        "n_efter": int(efter.sum()),
    }


def sup_f(data: pd.DataFrame) -> tuple[pd.Series, float]:
    """Chow-F for alle bruddatoer mellem 15 og 85 pct. af stikprøven."""
    n = len(data)
    fra, til = int(np.ceil(TRIM * n)), int(np.floor((1 - TRIM) * n))
    serie = {data.index[i]: chow_f_hurtig(data, i) for i in range(fra, til)}
    serie = pd.Series(serie)
    return serie, serie.max()


def chow_f_hurtig(data: pd.DataFrame, i: int) -> float:
    def ssr(d: pd.DataFrame) -> float:
        X = np.column_stack([np.ones(len(d)), d["x"]])
        rest = d["y"].to_numpy() - X @ np.linalg.lstsq(X, d["y"].to_numpy(), rcond=None)[0]
        return float(rest @ rest)

    n, k = len(data), 2
    ssr_u = ssr(data.iloc[:i]) + ssr(data.iloc[i:])
    return ((ssr(data) - ssr_u) / k) / (ssr_u / (n - 2 * k))


def sup_f_kritiske(k: int = 2, gentagelser: int = 20000, skridt: int = 2000, frø: int = 1) -> dict:
    """Simulerer sup over [TRIM, 1-TRIM] af k-dimensional Brownsk bro, normeret som i Andrews (1993)."""
    rng = np.random.default_rng(frø)
    t = np.arange(1, skridt + 1) / skridt
    maske = (t >= TRIM) & (t <= 1 - TRIM)
    maks = np.empty(gentagelser)
    for g in range(gentagelser):
        w = np.cumsum(rng.standard_normal((skridt, k)), axis=0) / np.sqrt(skridt)
        bro = (w - t[:, None] * w[-1])[maske]
        stat = (bro**2).sum(axis=1) / (t[maske] * (1 - t[maske]))
        maks[g] = stat.max() / k
    return {f"{int(100 * (1 - a))}pct": float(np.quantile(maks, 1 - a)) for a in (0.10, 0.05, 0.01)}


def rullende(data: pd.DataFrame, vindue: int) -> pd.Series:
    cov = data["y"].rolling(vindue).cov(data["x"])
    return (cov / data["x"].rolling(vindue).var()).dropna()


def figur_rullende(serier: dict[str, pd.Series]) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    for navn, serie in serier.items():
        ax.plot(serie.index, serie.values, label=navn, lw=1.3)
    for dato in BRUD.values():
        ax.axvline(dato, color="0.5", ls="--", lw=0.8)
    ax.axhline(1, color="0.8", lw=0.6)
    ax.set_ylabel("Beta mod MSCI Europe, 104 uger")
    dansk_akse(ax)
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    FIGURER.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURER / "rullende_beta.pdf")
    plt.close(fig)


PERIODENAVNE = {
    "hele": "Hele perioden, 2016 til 2026",
    "2016_2023": "Juni 2016 til august 2023",
    "krise": "September 2023 til august 2025",
    "efter_emission": "August 2025 til september 2026",
    "seneste_5_aar": "Seneste 5 år",
    "seneste_2_aar": "Seneste 2 år",
}


def tabeller(betaer: pd.DataFrame, brud: pd.DataFrame, kritiske: dict) -> None:
    o = betaer.loc["orsted"]
    kombinationer = [("msci", "ugentlig"), ("omxcgi", "ugentlig"), ("msci", "maanedlig")]
    rækker = []
    for periode, navn in PERIODENAVNE.items():
        række = [navn]
        for marked, frekvens in kombinationer:
            if (marked, frekvens, periode) in o.index:
                r = o.loc[(marked, frekvens, periode)]
                række += [tal(r["beta"]), f"({tal(r['se'])})"]
            else:
                række += ["--", ""]
        r = o.loc[("msci", "ugentlig", periode)]
        række += [tal(r["r2"]), str(int(r["n"]))]
        rækker.append(række)
    gem_tabel(
        "beta_orsted",
        [
            "",
            "\\multicolumn{2}{c}{MSCI, uge}",
            "\\multicolumn{2}{c}{OMXC, uge}",
            "\\multicolumn{2}{c}{MSCI, måned}",
            "$R^2$",
            "$n$",
        ],
        rækker,
        "lrlrlrlrr",
    )

    navne = {"chow_usa_krise": "Chow, 29. august 2023", "chow_emission": "Chow, 11. august 2025", "sup_f": "Sup-F"}
    rækker = []
    for test, navn in navne.items():
        række = [navn]
        for marked, frekvens in kombinationer:
            r = brud.loc[(frekvens, marked, test)]
            if test == "sup_f":
                stjerne = "**" if r["chow_f"] > kritiske["99pct"] else "*" if r["chow_f"] > kritiske["95pct"] else ""
                række += [f"{tal(r['chow_f'])}{stjerne}", pd.Timestamp(r["brud"]).strftime("%-d.%-m.%Y")]
            else:
                række += [tal(r["chow_f"]), tal(r["hac_wald_p"])]
        rækker.append(række)
        række = ["\\quad $\\beta$ før og efter"]
        for marked, frekvens in kombinationer:
            r = brud.loc[(frekvens, marked, test)]
            række += [tal(r["beta_foer"]), tal(r["beta_efter"])]
        rækker.append(række)
    gem_tabel(
        "beta_brud",
        ["", "\\multicolumn{2}{c}{MSCI, uge}", "\\multicolumn{2}{c}{OMXC, uge}", "\\multicolumn{2}{c}{MSCI, måned}"],
        rækker,
        "lrrrrrr",
    )


def main() -> None:
    rækker = []
    for frekvens in LAGS:
        for marked in MARKEDER:
            for selskab in SELSKABER if marked == "msci" else ["orsted"]:
                data = merafkast(frekvens, marked, selskab)
                for periode, (fra, til) in PERIODER.items():
                    udsnit = data.loc[fra:til]
                    if len(udsnit) < 24:
                        continue
                    r = ols(udsnit, frekvens)
                    rækker.append(
                        {"selskab": selskab, "marked": marked, "frekvens": frekvens, "periode": periode}
                        | r
                        | {"beta_blume": blume(r["beta"])}
                    )
    betaer = pd.DataFrame(rækker).set_index(["selskab", "marked", "frekvens", "periode"])
    gem(betaer, RESULTATER / "betaer.csv")

    brud = []
    kritiske = sup_f_kritiske()
    print("Simulerede kritiske værdier for sup-F (k=2, 15 pct. trimning):", kritiske)
    for frekvens, lags in LAGS.items():
        for marked in MARKEDER:
            data = merafkast(frekvens, marked, "orsted")
            for navn, dato in BRUD.items():
                brud.append({"frekvens": frekvens, "marked": marked, "test": f"chow_{navn}"} | chow(data, dato, lags))
            serie, maks = sup_f(data)
            brud.append(
                {
                    "frekvens": frekvens,
                    "marked": marked,
                    "test": "sup_f",
                    "brud": serie.idxmax().date(),
                    "chow_f": maks,
                    "kritisk_5pct": kritiske["95pct"],
                    "kritisk_1pct": kritiske["99pct"],
                }
                | {k: v for k, v in chow(data, serie.idxmax(), lags).items() if k.startswith("beta")}
            )
    brud = pd.DataFrame(brud).set_index(["frekvens", "marked", "test"])
    gem(brud, RESULTATER / "beta_brudtest.csv")
    tabeller(betaer, brud, kritiske)

    serier = {}
    for selskab in SELSKABER:
        serie = rullende(merafkast("ugentlig", "msci", selskab), ROLLENDE["ugentlig"])
        serier[NAVNE[selskab]] = serie
    gem(pd.DataFrame(serier), RESULTATER / "rullende_beta_ugentlig.csv")
    figur_rullende(
        {"Ørsted": serier["Ørsted"], "Peers, gennemsnit": pd.DataFrame(serier).drop(columns="Ørsted").mean(axis=1)}
    )

    o = betaer.loc[("orsted", "msci", "ugentlig")]
    rullende_o = serier["Ørsted"]
    gem_makroer(
        "tal_beta",
        {
            **{
                f"vol{n}": tal(o.loc[p, "vol_aarlig"], 0, True)
                for n, p in [("Foer", "2016_2023"), ("Krise", "krise"), ("Efter", "efter_emission")]
            },
            **{
                f"idioVol{n}": tal(o.loc[p, "idio_vol_aarlig"], 0, True)
                for n, p in [("Foer", "2016_2023"), ("Krise", "krise"), ("Efter", "efter_emission")]
            },
            **{
                f"rTo{n}": tal(o.loc[p, "r2"] * 100, 0)
                for n, p in [("Foer", "2016_2023"), ("Krise", "krise"), ("Efter", "efter_emission")]
            },
            "rullendeMaks": tal(rullende_o.max()),
            "rullendeMaksDato": f"{MAANEDER[rullende_o.idxmax().month - 1]} {rullende_o.idxmax().year}",
            "rullendeSidst": tal(rullende_o.iloc[-1]),
            "supFkritiskFem": tal(kritiske["95pct"]),
            "supFkritiskEt": tal(kritiske["99pct"]),
        },
    )

    vis = betaer.xs(("msci", "ugentlig"), level=("marked", "frekvens"))["beta"].unstack("periode")
    print(vis.round(2).to_string())


if __name__ == "__main__":
    main()
