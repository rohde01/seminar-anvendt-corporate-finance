# Todo til endelig aflevering 20. december

Prioriteret ud fra den skriftlige feedback i `written-feedback/received/` og formkravene i fagstudieordningen og rammestudieordningen for SAMF, afsnit 6.8.

## Skal gøres

1. **Forfatternes bidrag.** Hvert afsnit skal have en ansvarlig forfatter i indledningen og indholdsfortegnelsen. Kun indledning, konklusion og delkonklusioner må være fælles.
2. **Anslag før aflevering.** Kør `uv run analyse/tael_anslag.py` og byg opgaven igen efter sidste ændring, så forsiden har de rigtige tal. Grænsen er 54.000 anslag i hovedteksten og 28.800 i bilag.

## Gør ikke

- Ingen event study på spænd. Det kræver data, vi ikke har. Den står som begrænsning.
- Ingen diskontering af finansieringsstrømme med WACC.
- Ingen følsomhed over for swaprenten. Den går ud, fordi reset og ny hybrid bruger samme 5-årige swap.
