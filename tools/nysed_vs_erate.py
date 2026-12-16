"""Report where the NYSED (NYS Library) public library directory and USAC's E-rate records disagree.

  python3 tools/nysed_vs_erate.py erate_ny.sqlite reports/nysed_vs_erate.md

Reads data/nysl_libraries.csv (the directory), data/nysl_matches.csv (directory entry -> USAC BEN, from
tools/nysl_match.py), data/county_regions.csv and the database (run `erate.py remap` first so usac_county is filled).
The dashboard follows the directory wherever the two disagree; this file is the record of what differs.
"""
import csv, datetime as dt, os, sqlite3, sys
from collections import defaultdict

DB, OUT = sys.argv[1], sys.argv[2]
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")


def rd(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def money(x):
    return f"${x:,.0f}" if x else "–"


def md(s):
    return str(s or "").replace("|", "/")


nysl = rd("nysl_libraries.csv")
matches = rd("nysl_matches.csv")
members = {r["ben"]: r for r in rd("library_system_members.csv") if r["ben"]}
region = {r["county"]: r for r in rd("county_regions.csv")}

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
ent = {r["ben"]: r for r in con.execute("SELECT * FROM entities")}
req = dict(con.execute("SELECT ben, sum(requested) FROM frn_roll GROUP BY ben"))
system_offices = {"Library System", "Consortium"}

out = []
w = out.append
w("# NYSED library directory vs. E-rate (USAC) records")
w("")
w(f"Generated {dt.date.today():%Y-%m-%d} by `tools/nysed_vs_erate.py`. The NYSED directory is the NYS Library's "
  "[Find Your Public Library](https://nysl.nysed.gov/find-your-public-library) (762 libraries, retrieved 2026-12-11). "
  "E-rate records are USAC's entity data (opendata.usac.org, dataset 7i5i-83qf).")
w("")
w("**The dashboard treats NYSED as the official record.** Where the two disagree, the dashboard follows the directory "
  "for a library's public library system and county. \"Requested\" is the E-rate amount the BEN requested on Form 471s "
  "from FY2017 on.")
w("")

# 1. County
rows = []
for b, m in members.items():
    e = ent.get(b)
    if e and m.get("county") and e["usac_county"] and e["usac_county"] != m["county"]:
        uc = region.get(e["usac_county"], {})
        rows.append((e["name"], b, e["city"], e["zip"], e["usac_county"], m["county"], uc.get("council", ""),
                     e["council"], req.get(b) or 0))
rows.sort(key=lambda r: (r[5], r[0]))
w(f"## 1. County differs ({len(rows)})")
w("")
w("The directory gives a different county than USAC's address for the BEN (USAC's county comes from the entity's "
  "ZIP code, so a ZIP that crosses a county line can land in the wrong one). Councils follow county, so the council "
  "can change too.")
w("")
w("| Library | BEN | USAC city / ZIP | USAC county | NYSED county | Council (USAC → dashboard) | Requested |")
w("|---|---|---|---|---|---|---|")
for n, b, c, z, uc, nc, ucl, cl, r in rows:
    w(f"| {md(n)} | {b} | {md(c)} {z or ''} | {uc} | **{nc}** | {ucl} → {cl}{' ⚠' if ucl != cl else ''} | {money(r)} |")
w("")

# 2. System
rows = []
for b, m in members.items():
    e = ent.get(b)
    if not e or not m.get("source", "").startswith("NYSL"):
        continue
    by_county = region.get(e["usac_county"] or "", {}).get("public_library_system", "")
    par = ent.get(e["parent_ben"] or "")
    par_sys = ""
    if par is not None and par["system_kind"] == "library_system" and par["entity_type"] in system_offices | {"Library"}:
        par_sys = par["pls"] if par["ben"] != b else ""
    diffs = []
    if by_county and by_county != m["public_library_system"]:
        diffs.append(f"USAC county ({e['usac_county']}) → {by_county}")
    if par_sys and par_sys != m["public_library_system"] and par_sys not in ("Unmapped",):
        diffs.append(f"USAC parent {md(par['name'])} ({par['ben']}) → {par_sys}")
    if diffs:
        rows.append((e["name"], b, m["public_library_system"], "; ".join(diffs), req.get(b) or 0))
rows.sort(key=lambda r: (r[2], r[0]))
w(f"## 2. Public library system differs ({len(rows)})")
w("")
w("The directory's system differs from the system implied by USAC's data: the system for USAC's county, or the "
  "system of the library's USAC parent entity.")
w("")
w("| Library | BEN | NYSED system (used) | E-rate data implies | Requested |")
w("|---|---|---|---|---|")
for n, b, s, d, r in rows:
    w(f"| {md(n)} | {b} | **{s}** | {d} | {money(r)} |")
w("")

# 3. Directory libraries with no BEN
matched = {(m["nysl_name"], m["nysl_county"]) for m in matches}
cty = {"Saint Lawrence": "St. Lawrence"}
matched_addr = {r["address"] for r in nysl if ((r["name"] or "Cheektowaga Public Library"),
                                               cty.get(r["county"], r["county"])) in matched}
nob = [r for r in nysl if ((r["name"] or "Cheektowaga Public Library"), cty.get(r["county"], r["county"])) not in matched
       and r["address"] not in matched_addr]  # a second directory entry for an already-matched library
w(f"## 3. In the NYSED directory, no E-rate entity found ({len(nob)})")
w("")
w("No USAC BEN could be matched by name, county, ZIP or city, so most likely they have never registered for E-rate. "
  "A few may be registered under a quite different name; if you know the BEN, add it to "
  "`data/library_system_members.csv`.")
w("")
w("| Library | Address | County | NYSED system |")
w("|---|---|---|---|")
for r in sorted(nob, key=lambda r: (r["library_system"], r["name"])):
    w(f"| {md(r['name'] or '(no name: Cheektowaga Public Library)')} | {md(r['address'])} | {r['county']} | {r['library_system']} |")
w("")

# 4. E-rate libraries not in directory
listed = set(members)
rows = []
for b, e in ent.items():
    if e["entity_type"] not in ("Library", "Library System") or b in listed:
        continue
    if e["parent_ben"] in listed and e["region_source"] and "member_parent" in e["region_source"]:
        continue  # a branch/site of a directory library: follows its parent
    rows.append(e)
money_rows = sorted([e for e in rows if req.get(e["ben"])], key=lambda e: -(req.get(e["ben"]) or 0))
w(f"## 4. E-rate libraries not in the NYSED directory ({len(rows)}; {len(money_rows)} have requested funding)")
w("")
w("USAC entities typed Library or Library System that aren't matched to a directory library and aren't a branch of "
  "one. Most are system headquarters, academic, school, special or religious libraries, or duplicate or old BENs. "
  "The dashboard puts these by county or, for special libraries, under \"Independent (special library)\". "
  "This table lists the ones with funding requests.")
w("")
w("| Entity | BEN | USAC type | County | Dashboard system | Requested |")
w("|---|---|---|---|---|---|")
for e in money_rows:
    w(f"| {md(e['name'])} | {e['ben']} | {e['entity_type']} | {e['county']} | {md(e['pls'])} | {money(req.get(e['ben']))} |")
w("")

# 5. Several BENs for one library
grp = defaultdict(list)
for m in matches:
    grp[(m["nysl_name"], m["public_library_system"])].append(m)
dups = {k: v for k, v in grp.items() if len(v) > 1}
w(f"## 5. One directory library, several E-rate BENs ({len(dups)})")
w("")
w("USAC has more than one entity for the same library (often a main building, a branch, or an old registration). "
  "All are assigned to the library's system.")
w("")
w("| NYSED library | System | E-rate BENs (requested) |")
w("|---|---|---|")
for (n, s), v in sorted(dups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    w(f"| {md(n)} | {s} | " + "; ".join(f"{m['ben']} {md(m['name'])} ({money(float(m['requested'] or 0))})" for m in v) + " |")
w("")

# 6. Names
rows = [m for m in matches if m["match"] != "name"]
w(f"## 6. Names differ ({len(rows)})")
w("")
nv = sum(1 for m in rows if m.get("verified"))
w("Matched on ZIP, city or a close name rather than the same name. A wrong match here would put a BEN in the wrong "
  f"system, so these are checked by hand: {nv} of {len(rows)} verified (Verified column).")
w("")
w("| NYSED name | E-rate name | BEN | How matched | Verified |")
w("|---|---|---|---|---|")
for m in sorted(rows, key=lambda m: m["nysl_name"]):
    w(f"| {md(m['nysl_name'])} | {md(m['name'])} | {m['ben']} | {m['match']} | {m.get('verified') or 'no'} |")
w("")

os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("wrote", OUT)
