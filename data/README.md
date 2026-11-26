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
| Ratinghistorik | Ørsted, nyheder, prospekter | Hentet, 2016 til 2026 |
| Markedsrisikopræmie og faktorer | Damodaran, Kenneth French, Fernandez | Hentet. Fernandez 2026 mangler landetal |
| Kurser på hybrider og seniorobligationer | Börse Frankfurt | Hentet for 15 af 18 obligationer |
| EUR-swaprenter | Raiffeisen Zertifikate | Kun maj til november 2026 |
| CDS-spænd | | Ikke tilgængelig. Obligationsspænd bruges i stedet |
| Peers' kapitalstruktur | Årsrapporter | Hentet, 2016 til 2025 |
| Analytikerkonsensus | Ørsteds egen konsensus | Hentet pr. 26. oktober 2026 |
| Nyudstedte hybrider og udeladte calls | Final terms, pressemeddelelser, nyheder | Hentet |

Data uden script er indsamlet manuelt fra webkilder i november 2026. Kilden står ved hver række eller i mappens README.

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

`fernandez.csv` har markedsrisikopræmien fra Fernandez' survey 2025 for Danmark, Tyskland, Spanien, Portugal og Storbritannien. For Danmark er gennemsnittet 5,1 pct. og medianen 5,4 pct. ud fra 17 svar. Udgaven fra 2026 ligger på SSRN, men landetallene kunne ikke hentes og skal aflæses manuelt.

### `raa/peers`

`kapitalstruktur_aarsrapporter.csv` har nettogæld efter selskabets egen definition, hybridkapital, aktieantal og en kontrolberegnet markedsværdi for RWE, EDPR, Iberdrola og SSE i regnskabsårene 2016 til 2025. Kolonnen `note` beskriver definitionen og kilden med sidetal for hvert år. Definitionerne er meget forskellige. RWE regner pensioner og atomhensættelser med, EDPR kun finansiel gæld, og Iberdrola har store hybrider bogført som egenkapital. Det skal håndteres ensartet, når gearingen fjernes fra betaerne.

`yahoo_balancer.csv` er Yahoos balancetal for 2022 til 2025. De følger ikke selskabernes definitioner og bruges kun som kontrol.

Yahoo registrerer EDPR's scrip-udbytter i 2023 og 2024 som splits. Det påvirker kun kolonnen `luk`, ikke den udbyttejusterede kurs, som afkastene bygger på.

### `raa/obligationskurser`

Daglige kurser i procent af pålydende fra Börse Frankfurt (live.deutsche-boerse.com) for 15 af Ørsteds obligationer, én fil pr. ISIN, fra udstedelse eller januar 2016 til 25. november 2026. Kurserne er aflæst fra sidens kurshistorik. Den blå EUR-obligation XS2635408599 og GBP-obligationerne XS1997070781 og XS1997070864 handles ikke i Frankfurt. Kurserne er overvejende market maker-kurser med næsten ingen registreret omsætning, så de er indikative.

### `raa/swap`

`swaprenter_raiffeisen.csv` har EUR-swaprenter mod 6M EURIBOR for 1, 2, 3, 4, 5, 7, 10 og 25 år fra 30. maj til 26. november 2026. 2- og 10-årsrenterne er ICE Swap Rate-fixings, de øvrige er Raiffeisens swapsatser fra FactSet. Data er aflæst fra graferne på raiffeisenzertifikate.at. Tidsstemplerne er kl. 12 UTC og omfatter også weekender med uændret værdi. Pr. 30. september 2026 er den 5-årige swap 3,591 pct.

### `raa/rating`

`ratinghistorik.csv` har Ørsteds ratings hos Moody's, S&P og Fitch fra 2016 til 2026 for udsteder, senior og hybrid, med kilde for hver række. Rækker med handlingen "status" er aflæsninger fra rapporter og ikke ratinghandlinger. Flere rækker er kun belagt via nyhedsuddrag, hvilket står i `note`. `egenkapitalandel.md` beskriver bureauernes egenkapitalandel for hybriderne.

### `raa/konsensus`

Ørsteds egen indsamlede analytikerkonsensus fra 13 mæglere, opdateret 26. oktober 2026. Se mappens README.

### `raa/hybridmarked`

| Fil | Indhold |
| --- | --- |
| `nyudstedelser.csv` | 53 EUR-hybrider fra europæiske forsynings- og energiselskaber 2024 til september 2026 med margin over mid-swap for 51 af dem |
| `udeladte_calls.csv` | 19 udeladte første calls på AT1 og corporate hybrider, herunder Santander 2019 og Aroundtown 2023, med markedsreaktion hvor den er dokumenteret |
| `litteratur.md` | Kilder om omdømmeomkostningen ved udeladte calls, herunder Ørsteds egen udtalelse i emissionsprospektet om forventningen til call i 2027 |

Udstederrating og ISIN mangler i en del rækker. Se kolonnen `note`.

### `raa/dokumenter`

Årsrapporter 2016 til 2025, emissionsprospektet fra september 2025, delårsrapporter for 9M 2025, Q1, H1 og Q3 2026, nøgletalsark i Excel, prospekter og term sheets for alle fem hybrider og final terms for EUR-seniorobligationerne. Final terms for de to EUR-obligationer med forfald i 2028 og for dem med forfald i 2029 og 2033 er scannede PDF'er uden tekst. Deres kupon og forfald er taget fra Ørsteds obligationsside.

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

**Emissionsfaktoren.** Første handelsdag uden tegningsret var 17. september 2025 ifølge emissionsprospektet. Yahoos rå kurser springer fejlagtigt allerede 8. september 2025 og giver dér et afkast på -44,9 pct. Nasdaq korrigerer kurserne før ex-dagen med faktoren 1,79922. Den svarer præcis til kursen med tegningsret delt med TERP ved 15 nye aktier for hver 7 til 66,60 kr., når lukkekursen 16. september 2025 er 191,10 kr. Det gælder kun for netop den kurs, så faktoren er konsistent med prospektet. `byg_afkast.py` udskriver kontrollen. Ørsted nævner selv "ca. 1,8" i nøgletalsarket.

**Udbytter.** Ørsted har udbetalt 6,00, 9,00, 9,75, 10,50, 11,50, 12,50 og 13,50 kr. pr. aktie i 2017 til 2023 og intet siden. Ex-datoerne er Yahoos. Ex-datoen 11. april 2022 passer med, at generalforsamlingen i 2022 blev holdt i april ifølge årsrapporten. Datoerne er ikke afstemt dag for dag. En fejl på en enkelt handelsdag kan højst flytte et udbytte til nabougen.

**Peers.** Yahoos udbyttejusterede kurser har ingen tegn på fejl fra scrip-udbytter hos Iberdrola og EDPR. De største daglige bevægelser kan alle forklares af kendte begivenheder.

**EUR-swaprenter.** Kun seks måneders historik er tilgængelig, fra 30. maj til 26. november 2026. Raiffeisen kræver bekræftelse af en juridisk disclaimer med bopælsland for at vise længere perioder, og den er ikke bekræftet. FRED fjernede ICE-swaprenterne i januar 2022. Investing.com viser uden login kun den seneste måned. BlueGammas vilkår forbyder automatisk hentning og lagring. Historiske spænd for hybriderne før maj 2026 må derfor regnes mod AAA- eller Bund-kurven.

**CDS.** Ørsteds CDS findes ikke i frie kilder. Obligationsspænd beregnet ud fra `raa/obligationskurser` og swap- eller AAA-kurven er erstatningen.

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
| 5-årig EUR-swap | 3,591 pct. | Raiffeisen |
| Kurs på hybriden XS2010036874 | 96,975 | Börse Frankfurt |
| Fernandez' markedsrisikopræmie for Danmark, 2025 | 5,1 pct. i gennemsnit, 5,4 pct. i median | Fernandez m.fl. |

Q3-rapporten den 5. november 2026 ligger efter cut-off. Den viser nettogæld på 37.742 mio. kr. og FFO / justeret nettogæld på 37,3 pct. pr. 30. september 2026. Den skal kommenteres i diskussionen.
