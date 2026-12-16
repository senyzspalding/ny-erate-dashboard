#!/usr/bin/env python3
"""Rebuild data/nysed_districts.csv and data/nysed_schools.csv from the NYSED report card database.

The district -> BOCES list comes from NYSED's School Report Card database (data.nysed.gov,
"Report Card Database", e.g. SRC2026.zip). It is an Access file, so export two tables with mdbtools first:

  unzip SRC2026.zip SRC2026_Group1.mdb
  mdb-export SRC2026_Group1.mdb 'BOCES and N/RC'       > boces_nrc.csv
  mdb-export SRC2026_Group1.mdb 'Institution Grouping' > inst.csv
  python3 tools/nysed_boces.py boces_nrc.csv inst.csv

Only the latest YEAR in the BOCES table is used. Districts that are in the institution list but have
no rows in the BOCES table (a few tiny common school districts) are written with a blank boces_cd;
erate.py gives those the BOCES most districts in their county belong to.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")


def main(boces_csv, inst_csv):
    rows = list(csv.DictReader(open(boces_csv, newline="", encoding="utf-8")))
    year = max(r["YEAR"] for r in rows)
    rows = [r for r in rows if r["YEAR"] == year]
    districts, schools = {}, []
    for r in rows:
        county = r["COUNTY_NAME"].title()
        if r["DISTRICT_CD"]:
            districts[r["DISTRICT_CD"]] = [r["DISTRICT_CD"], r["DISTRICT_NAME"], county, r["BOCES_CD"]]
        schools.append([r["ENTITY_CD"], r["SCHOOL_NAME"], r["DISTRICT_CD"], r["BOCES_CD"], county,
                        "Yes" if "Charter" in r["NEEDS_INDEX_DESCRIPTION"] or not r["DISTRICT_CD"] else ""])
    for g in csv.DictReader(open(inst_csv, newline="", encoding="utf-8")):
        if g["GROUP_CODE"] == "5" and g["ENTITY_CD"][:8] not in districts:
            districts[g["ENTITY_CD"][:8]] = [g["ENTITY_CD"][:8], g["ENTITY_NAME"], "", ""]
    with open(os.path.join(DATA, "nysed_districts.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["district_cd", "district_name", "county", "boces_cd"])
        w.writerows(sorted(districts.values()))
    with open(os.path.join(DATA, "nysed_schools.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["entity_cd", "school_name", "district_cd", "boces_cd", "county", "charter"])
        w.writerows(sorted(schools))
    print(f"NYSED report card {year}: {len(districts)} districts, {len(schools)} schools -> {DATA}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
