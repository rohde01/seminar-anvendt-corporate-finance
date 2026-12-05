# Feedback på seminaropgave

- **Til:** Frederik Lindorff Ommen, nwl826@alumni.ku.dk
- **Opgave:** Den sande pris på vækst
- **Dato:** 5. december 2026

Hej Frederik

Tak for dit udkast. Jeg har især set på indledningen, og på om resultaterne svarer på problemformuleringen.

Det fungerer godt:

1. Jeg kan godt lide, at opgaven bygger på Flatpays egne kohortedata og kontraktvilkår. Det giver en konkret problemstilling med høj praktisk relevans.
2. Kontrollen mod Flatpays interne beregning på 19,18 % styrker troværdigheden, og du er ærlig om, at den kun tester implementeringen og ikke fortolkningen af vilkårene.
3. Sammenligningen af den naive rente på 11,3 % og den sande rente på 19,2 % viser tydeligt, hvorfor prisformatet betyder noget.

Det vil forbedre opgaven mest:

1. Jeg synes, din anbefaling om at se på mere end rentesatsen er rigtig god, og den kunne samles i ét mål. Effektiv rente og samlet betaling kan pege i hver sin retning, som ved Capchase, og det skyldes, at samlet betaling ikke tager højde for tidsværdien. Måske kunne du beregne nutidsværdien af hver finansiering ved Flatpays alternative kapitalomkostning. Så samles sweep-andelen, værdien af likviditet og alternativerne naturligt, og du kan vise, hvornår hvert alternativ bliver billigst.
2. Det kunne være spændende at give læseren et pejlemærke for, om 18,7 % er dyrt eller billigt. Du er allerede inde på det i afsnit 6.1, hvor du nævner egenkapital som alternativet. For en scale-up i sen vækstfase ligger investorernes afkastkrav ofte over 20 %, så en sammenligning med Flatpays egenkapitalomkostning i indledning og konklusion kunne styrke dit resultat.
3. Det er godt, at du tester robustheden på tværs af kohorter, men stabiliteten er nok i høj grad mekanisk, fordi trappetrinsformlen netop normaliserer prisen. Da kun 14,3 % af volumen er afviklet, kunne noget af pladsen måske bruges på at fremskrive de uafviklede kohorter og teste advance rate og friperiode.

Mvh. Carl-Emil
