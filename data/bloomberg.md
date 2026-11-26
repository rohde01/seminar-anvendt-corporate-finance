# Bestillingsliste til Bloomberg

Det her er de data, der ikke findes som frie data. Alt kan hentes i én session med Excel-tilføjelsen og formlerne nedenfor. Eksportér hvert ark som CSV til `data/raa/bloomberg/` med filnavnet under hver overskrift. Brug periodeslut 30. september 2026, som er data cut-off.

Hvis I kun får adgang til LSEG Workspace, er felterne de samme i princippet. Uden nogen terminal kan kurserne på obligationerne hentes manuelt som CSV under "Historische Kurse" på boerse-frankfurt.de for hver ISIN. Så skal effektive renter og spænd beregnes selv ud fra `data/obligationer.csv`.

## 1. Ørsteds obligationer, dagligt

Gem som `obligationer_kurser.csv`.

Alle ISIN'er i `data/obligationer.csv`. Startdato er udstedelsesdatoen, dog tidligst 1. januar 2019.

```
=BDH("XS2010036874 Corp","PX_BID,PX_ASK,PX_LAST,YLD_YTM_MID,YLD_CNV_MID,Z_SPRD_MID,ASSET_SWAP_SPD_MID","2019-12-09","2026-09-30","Dir=V","Dts=S")
```

`YLD_CNV_MID` er yield to worst. For hybriderne er den typisk renten til første call. Notér også fra `YAS` renten pr. 30. september 2026 under antagelse af, at hybriden ikke indfries. I `YAS` kan I indtaste en antaget nulstillingsrente.

## 2. EUR-swapkurven, dagligt 2016 til 2026

Gem som `swaprenter_eur.csv`.

```
=BDH("EUSA1 Curncy,EUSA2 Curncy,EUSA3 Curncy,EUSA5 Curncy,EUSA6 Curncy,EUSA7 Curncy,EUSA10 Curncy,EUSA30 Curncy","PX_LAST","2016-06-01","2026-09-30")
```

EUSA5 er referencerenten for nulstillingen den 9. december 2027. Fremadrenten for 5 år om 1 år kan beregnes ud fra EUSA1 og EUSA6, eller aflæses i `FWCV`. Hent også selve ICE Swap Rate-fixingen for 5 år, fordi prospektet henviser til skærmen ICESWAP2/EURSFIXA. Find tickeren med `SECF`, den hedder typisk `EUAMDB05 Index`.

GBP-hybriden nulstilles mod en 5-årig gilt. Hent PX_LAST for `GUKG5 Index`.

## 3. Ørsteds CDS, dagligt 2019 til 2026

Gem som `cds.csv`.

Find tickerne med `ORSTED Corp CDSD`. Hent 5-årig senior CDS i EUR og eventuelt efterstillet CDS.

```
=BDH("<ticker fra CDSD>","PX_LAST","2019-01-01","2026-09-30")
```

## 4. Ørsteds ratings

Gem som `ratinghistorik.csv`.

Hent hele historikken fra Moody's, Fitch og S&P med outlooks og datoer fra `ORSTED DC Equity RATC` eller `ORSTED Corp RATC`. Notér datoen, hvor S&P's rating blev trukket tilbage.

## 5. Peers' gæld og markedsværdi, årligt 2016 til 2025

Gem som `peers_kapitalstruktur.csv`.

Til at fjerne gearingen fra peer-betaerne. Yahoo dækker kun 2022 til 2025, og deres nettogæld følger ikke selskabernes definition.

```
=BDH("ORSTED DC Equity,RWE GY Equity,EDPR PL Equity,IBE SM Equity,SSE LN Equity","CUR_MKT_CAP,NET_DEBT,SHORT_AND_LONG_TERM_DEBT,BS_CASH_NEAR_CASH_ITEM,BS_TOT_HYBRID_CAP","2016-12-31","2025-12-31","Per=Y","Dir=V")
```

Hvis `BS_TOT_HYBRID_CAP` ikke findes, så notér peers' hybridkapital fra `DDIS`.

## 6. Konsensus for Ørsted pr. 30. september 2026

Gem som `analytikerforventninger.csv`.

Til den implicitte kapitalomkostning efter Gebhardt, Lee og Swaminathan (2001).

```
=BDH("ORSTED DC Equity","BEST_EPS,BEST_DPS,BEST_BPS","2026-09-30","2026-09-30","BEST_FPERIOD_OVERRIDE","1BF")
```

Gentag med 2BF og 3BF. Hent også BEST_TARGET_PRICE, BEST_EST_LONG_TERM_GROWTH og BEST_ANALYST_RECS_BULK. Brug værdierne pr. 30. september 2026, ikke dagens.

## 7. Spænd ved nyudstedelse

Gem som `sammenlignelige_hybrider.csv`.

Til at vurdere, hvad en ny hybrid ville koste. Brug `SRCH` til at finde EUR-hybrider fra europæiske forsyningsselskaber, der er udstedt 2023 til 2026 og vurderet BB+ til BBB-. Peers' hybrider fra RWE, EDP, Iberdrola, SSE og Vattenfall er oplagte. Notér for hver hybrid ISIN, udstedelsesdato, kupon, første call, margin over mid-swap ved udstedelse og Z_SPRD_MID pr. 30. september 2026.

## 8. Tidligere udeladte indfrielser

Gem som `udeladte_indfrielser.csv`.

Til omdømmeomkostningen. Hent kurs og spænd fra 3 måneder før til 6 måneder efter call-datoen for Santanders AT1 på 6,25 pct. med første call i marts 2019 og Aroundtowns hybrider ved første call i 2023. Søg andre eksempler med `SRCH`, gerne europæiske forsyningsselskaber.
