# Data

Data cut-off er 30. september 2026, jf. aftalepapiret. Alle scripts henter til og med den dato.

## Sådan hentes data igen

Kræver [uv](https://docs.astral.sh/uv/) og `pdftotext` fra Poppler.

```bash
uv run analyse/hent_kurser.py
uv run analyse/hent_renter.py
uv run analyse/hent_mrp.py
uv run analyse/hent_peers_balance.py
uv run analyse/hent_dokumenter.py
uv run analyse/udtraek_noegletal.py
uv run analyse/byg_afkast.py
```

`hent_mrp.py` sætter hentedatoen på Damodarans filer, fordi han opdaterer dem løbende. PDF'erne fra Ørsted og deres tekstudtræk er ikke i git, men hentes igen af `hent_dokumenter.py` ud fra `kilder_orsted.csv`.

## Status i forhold til dispositionen

| Data | Kilde | Status |
| --- | --- | --- |
| Ørsteds aktiekurser og udbytter | Nasdaq Nordic, Yahoo | Hentet |
| Peers og indeks | Yahoo, MSCI, Nasdaq Nordic | Hentet |
| Rentekurver | ECB, Bundesbank | Hentet. Nationalbanken har ingen relevante serier |
| Regnskaber, prospekter og obligationsvilkår | Ørsteds investorside | Hentet og vilkår verificeret |
| Ratingmeddelelser | Moody's, Fitch | Mangler. Indgår i Bloomberg-listen |
| Markedsrisikopræmie og faktorer | Damodaran, Kenneth French | Hentet. Fernandez' survey skal læses manuelt på SSRN |
| Kurser på hybrider og seniorobligationer | Bloomberg eller LSEG | Mangler adgang, se `bloomberg.md` |
| EUR-swaprenter | Bloomberg eller LSEG | Mangler adgang, se `bloomberg.md` |
| CDS-spænd | Bloomberg eller LSEG | Mangler adgang, se `bloomberg.md` |
| Peers' kapitalstruktur | Yahoo, senere Bloomberg | Kun 2022 til 2025 fra Yahoo |
| Analytikerkonsensus | Bloomberg | Mangler, se `bloomberg.md` |

## Filer

### `raa/kurser`

| Fil | Indhold |
| --- | --- |
| `nasdaq_orsted.csv` | Ørsted, daglig lukkekurs i DKK fra 28. november 2016. Korrigeret for emissionen, ikke for udbytter |
| `nasdaq_omxcgi.csv` | OMX Copenhagen GI fra 28. november 2016 |
| `yahoo_*.csv` | Ørsted og peers: rå kurs, udbyttejusteret kurs, udbytter og splits. SSE er i pence |
| `msci_europe_eur.csv` | MSCI Europe, gross og net return i EUR. MSCI-kode 990500, korrelation 0,999 med STOXX 600 |
| `ecb_valutakurser.csv` | DKK og GBP pr. EUR |

Nasdaqs API har kun data fra 28. november 2016. Ørsted fra børsnoteringen 9. juni 2016 kommer derfor fra Yahoo og omregnes til Nasdaqs skala. Overgangen er kontrolleret og giver identiske afkast.

### `raa/renter`

| Fil | Indhold |
| --- | --- |
| `ecb_aaa_spotrenter.csv` | ECB's AAA-kurve, nulkuponrenter fra 3 måneder til 30 år, Svensson, kontinuerlig forrentning |
| `ecb_estr.csv` | €STR fra oktober 2019 |
| `bundesbank_nulkuponrenter.csv` | Tyske nulkuponrenter fra 1 til 30 år |

### `raa/mrp`

Damodarans implicitte ERP pr. år og pr. måned, landerisikopræmier, ratingspænd og europæiske branchebetaer samt French' europæiske faktorer, dagligt og månedligt i USD.

### `raa/peers`

`yahoo_balancer.csv` med gæld, likvider, egenkapital og aktieantal for Ørsted og peers. Yahoos nettogæld følger ikke selskabernes definition. For Ørsted er den 45,4 mia. kr. ultimo 2025 mod 19,0 mia. kr. rapporteret. Brug kun tallene som udgangspunkt.

### `raa/dokumenter`

Årsrapporter 2016 til 2025, delårsrapporter for 9M 2025, Q1, H1 og Q3 2026, nøgletalsark i Excel, prospekter og term sheets for alle fem hybrider og final terms for EUR-seniorobligationerne. Final terms for de to EUR-obligationer med forfald i 2028 og for dem med forfald i 2029 og 2033 er scannede PDF'er uden tekst. Deres kupon og forfald er taget fra Ørsteds obligationsside.

### `obligationer.csv`

Stamdata for Ørsteds hybrider og seniorobligationer i EUR og GBP. Hybridernes kalds- og nulstillingsdatoer, marginer og step-ups er verificeret i prospekterne. TWD-obligationerne er udeladt.

### `behandlet`

| Fil | Indhold |
| --- | --- |
| `totalafkastindeks_lokal_valuta.csv`, `totalafkastindeks_eur.csv` | Daglige totalafkastindeks |
| `afkast_ugentlig_*.csv`, `afkast_maanedlig_*.csv` | Simple afkast, ugentligt onsdag til onsdag og månedligt, med risikofri rente `rf` for samme periode |
| `orsted_noegletal.csv` | Ørsteds nøgletalsark i lang form: ark, nøgletal, periode og værdi |

Risikofri rente er ECB's 3-måneders AAA-spotrente ved periodens start.

## Forbehold og valg

**Emissionsfaktoren.** Nasdaq og Yahoo korrigerer Ørsteds kurser før 8. september 2025 med faktoren 1,7992. Den teoretiske faktor ud fra 15 nye aktier for hver 7 til 66,60 kr. og lukkekursen 204,50 kr. den 5. september 2025 er 1,8511, svarende til en TERP på 110,48 kr. Ørsted selv nævner "ca. 1,8" i nøgletalsarket. Med den teoretiske faktor er afkastet på ex-dagen +1,98 pct. Med Nasdaqs faktor er det -0,88 pct. Kolonnen `orsted` bruger den teoretiske faktor, og `orsted_nasdaqfaktor` bruger Nasdaqs, så valget kan testes som robusthed.

**Udbytter.** Ørsted har udbetalt 6,00, 9,00, 9,75, 10,50, 11,50, 12,50 og 13,50 kr. pr. aktie i 2017 til 2023 og intet siden. Ex-datoerne er Yahoos og er ikke afstemt med selskabsmeddelelserne. Ex-datoen 11. april 2022 bør tjekkes.

**Peers.** Yahoos udbyttejusterede kurser har ingen tegn på fejl fra scrip-udbytter hos Iberdrola og EDPR. De største daglige bevægelser kan alle forklares af kendte begivenheder.

**EUR-swaprenter.** Der findes ingen fri kilde, der må hentes og gemmes. BlueGammas vilkår forbyder automatisk hentning og lagring, og Investing.com kræver login. AAA-kurven er ikke en erstatning, fordi nulstillingen sker mod mid-swap.

## Nøgletal pr. cut-off

| | Værdi | Kilde |
| --- | --- | --- |
| Aktiekurs 30. september 2026 | 135,35 kr. | Nasdaq Nordic |
| Antal aktier | 1.321,1 mio. | Nøgletalsark Q2 2026 |
| Markedsværdi af egenkapitalen | 178,8 mia. kr. | Beregnet |
| Nettorentebærende gæld 30. juni 2026 | 21.960 mio. kr. | Nøgletalsark Q2 2026 |
| Justeret nettogæld 30. juni 2026 | 33.931 mio. kr. | Nøgletalsark Q2 2026 |
| FFO / justeret nettogæld, 12 mdr. til 30. juni 2026 | 44,6 pct. | Nøgletalsark Q2 2026 |
| Hybridkapital, bogført værdi | 20.955 mio. kr. | Nøgletalsark Q2 2026 |
| Egenkapital til aktionærer | 122.970 mio. kr. | Nøgletalsark Q2 2026 |
| Ørsteds diskonteringsrente for USA efter skat, 30. juni 2026 | 6,00 til 7,00 pct. | Delårsrapport H1 2026 |
| Samme, 31. december 2025 | 5,50 til 6,75 pct. | Årsrapport 2025 |
| AAA-spotrente 5 år og 10 år | 3,29 og 3,58 pct. | ECB |
| Tysk nulkuponrente 10 år | 3,64 pct. | Bundesbank |
| €STR | 2,44 pct. | ECB |
| Damodarans implicitte ERP 1. oktober 2026 | 3,70 pct. | Damodaran |
| Damodarans ERP for Danmark, januar 2026 | 4,23 pct. uden landerisikopræmie | Damodaran |
| Dansk selskabsskat | 22 pct. | Damodaran |

Q3-rapporten den 5. november 2026 ligger efter cut-off. Den viser nettogæld på 37.742 mio. kr. og FFO / justeret nettogæld på 37,3 pct. pr. 30. september 2026. Den skal kommenteres i diskussionen.
