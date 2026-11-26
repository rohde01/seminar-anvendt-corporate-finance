"""Henter data til markedsrisikopræmien, ratingspænd og faktorer.

Kilder:
- Damodaran (NYU Stern): implicit ERP pr. år og pr. måned, landerisikopræmier,
  ratingbaserede spænd og europæiske branchebetaer.
- Kenneth French: europæiske Fama-French-faktorer i USD.

Filerne gemmes uændrede i data/raa/mrp, fordi Damodaran opdaterer dem løbende.
Filnavnet får hentedatoen med, så den version vi bruger kan genfindes.

Kør: uv run analyse/hent_mrp.py
"""

import io
import zipfile
from datetime import date

from faelles import RAA, hent

DAMODARAN = "https://pages.stern.nyu.edu/~adamodar/pc/"
FILER = {
    "damodaran_implicit_erp_aar.xls": "datasets/histimpl.xls",
    "damodaran_implicit_erp_maaned.xlsx": "implprem/ERPbymonth.xlsx",
    "damodaran_landerisikopraemier.xlsx": "datasets/ctryprem.xlsx",
    "damodaran_ratingspaend.xls": "ratings.xls",
    "damodaran_betaer_europa.xls": "datasets/betaEurope.xls",
}

FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FAKTORER = ["Europe_3_Factors_CSV.zip", "Europe_3_Factors_Daily_CSV.zip"]


def main() -> None:
    mappe = RAA / "mrp"
    mappe.mkdir(parents=True, exist_ok=True)
    stempel = date.today().isoformat()

    for navn, sti in FILER.items():
        fil = mappe / navn.replace(".", f"_{stempel}.", 1)
        fil.write_bytes(hent(DAMODARAN + sti).content)
        print(f"Gemt {fil.name}")

    for navn in FAKTORER:
        with zipfile.ZipFile(io.BytesIO(hent(FRENCH + navn).content)) as z:
            for indhold in z.namelist():
                (mappe / f"french_{indhold.lower()}").write_bytes(z.read(indhold))
                print(f"Gemt french_{indhold.lower()}")


if __name__ == "__main__":
    main()
