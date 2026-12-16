"""Match NYSL "Find Your Public Library" entries to USAC library BENs (see tools/nysl_scrape.py).

  python3 tools/nysl_match.py data/nysl_libraries.csv erate_ny.sqlite matches.csv

Writes one row per matched BEN with the NYSL system, the system the dashboard gives it now, and how it
matched (name / zip+fuzzy / city / any_county). Review it, then merge into data/library_system_members.csv.
The directory is the official record: merge its system AND county (nysl_county -> the member list's county column).
"""
import csv, difflib, re, sqlite3, sys
from collections import defaultdict

NYSL, DB, OUT = sys.argv[1:4]
SYS = {"Brooklyn Public Library System": "Brooklyn Public Library",
       "Buffalo and Erie County Public Library System": "Buffalo & Erie County Public Library",
       "New York Public Library System": "The New York Public Library",
       "Onondaga County Public Library System": "Onondaga County Public Library",
       "Queens Borough Public Library System": "Queens Borough Public Library"}
STOP = {"library", "libraries", "public", "free", "memorial", "the", "of", "and", "association", "assoc", "assn",
        "inc", "district", "dist", "community", "town", "village", "lib", "pub", "pl", "fl", "society",
        "reading", "room", "center", "centre", "ctr", "school", "sch", "central", "csd", "city", "county", "co",
        "branch", "main", "new", "york", "ny", "b", "e", "s", "w", "n"}
ABBR = {"st": "saint", "mt": "mount", "ft": "fort", "pt": "port", "hts": "heights", "e": "east", "w": "west",
        "n": "north", "s": "south"}


def core(n):
    s = (n or "").lower().replace("&", " ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(t for t in (ABBR.get(t, t) for t in s.split()) if t not in STOP)


def county_norm(c):
    return {"Saint Lawrence": "St. Lawrence", "Ondeida": "Oneida"}.get(c, c)


nysl = list(csv.DictReader(open(NYSL, encoding="utf-8")))
for r in nysl:
    if not r["name"] and r["address"].startswith("1030 Losson Road"):
        r["name"] = "Cheektowaga Public Library"
    m = re.search(r",\s*([^,]+),\s*(\d{4,5})\s*$", r["address"])
    r["city"], r["zip"] = (m.group(1).strip().lower(), m.group(2).zfill(5)) if m else ("", "")
    r["county"] = county_norm(r["county"])
    r["system"] = SYS.get(r["library_system"], r["library_system"])
    r["core"] = core(r["name"])

con = sqlite3.connect(DB)
usac = [dict(zip(("ben", "name", "type", "city", "zip", "county", "pls", "src", "parent"), x)) for x in con.execute(
    "SELECT ben, name, entity_type, city, zip, county, pls, region_source, parent_ben FROM entities "
    "WHERE entity_type IN ('Library', 'Library System') OR (system_kind = 'library_system' AND name LIKE '%librar%')")]
spent = dict(con.execute("SELECT ben, sum(requested) FROM frn_roll GROUP BY ben"))
for u in usac:
    u["core"], u["city_l"] = core(u["name"]), (u["city"] or "").lower()

by_county = defaultdict(list)
for u in usac:
    by_county[u["county"]].append(u)

matches, unmatched = [], []
for r in nysl:
    cands = by_county.get(r["county"], [])
    best, how = [], ""
    ex = [u for u in cands if u["core"] and u["core"] == r["core"]]
    if len(ex) > 1:  # same name in the county: prefer same ZIP / city
        ex = [u for u in ex if u["zip"] == r["zip"]] or [u for u in ex if u["city_l"] == r["city"]] or ex
    if ex:
        best, how = ex, "name"
    if not best and r["core"]:
        sc = sorted(((difflib.SequenceMatcher(None, r["core"], u["core"]).ratio(), u) for u in cands if u["core"]),
                    key=lambda x: -x[0])
        z = [(s, u) for s, u in sc if u["zip"] == r["zip"] and s >= 0.6]
        if z:
            best, how = [z[0][1]], f"zip+fuzzy {z[0][0]:.2f}"
        elif sc and sc[0][0] >= 0.85 and (len(sc) == 1 or sc[1][0] < sc[0][0] - 0.05):
            best, how = [sc[0][1]], f"fuzzy {sc[0][0]:.2f}"
    if not best and r["core"]:  # USAC's county is sometimes wrong: same ZIP or same name anywhere
        z = sorted(((difflib.SequenceMatcher(None, r["core"], u["core"]).ratio(), u) for u in usac
                    if u["core"] and u["zip"] == r["zip"]), key=lambda x: -x[0])
        if z and z[0][0] >= 0.6:
            best, how = [z[0][1]], f"zip_any_county {z[0][0]:.2f}"
        else:
            ex = [u for u in usac if u["core"] == r["core"] and len(r["core"]) >= 6]
            if len(ex) == 1:
                best, how = ex, "name_any_county"
    if not best:  # name has only generic words ("Public Library"): use the city
        c = [u for u in cands if u["city_l"] == r["city"] and r["city"] and
             (not u["core"] or u["core"] in r["city"] or r["city"] in u["core"])]
        if len(c) == 1:
            best, how = c, "city"
    if best:
        for u in best:
            matches.append((r, u, how))
    else:
        unmatched.append(r)

with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["public_library_system", "ben", "name", "url", "nysl_name", "nysl_county", "match", "county_pls",
                "requested"])
    for r, u, how in sorted(matches, key=lambda x: (x[0]["system"], x[1]["name"])):
        w.writerow([r["system"], u["ben"], u["name"], r["url"], r["name"], r["county"], how, u["pls"],
                    round(spent.get(u["ben"]) or 0)])
print(f"{len(nysl)} NYSL libraries: {len({id(m[0]) for m in matches})} matched to {len(matches)} BENs, "
      f"{len(unmatched)} unmatched")
for r in unmatched:
    print("  UNMATCHED", r["system"][:22], "|", r["name"], "|", r["address"], "|", r["county"])
