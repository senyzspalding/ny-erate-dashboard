#!/usr/bin/env python3
"""
NY E-rate data loader.

Pulls New York rows from USAC Open Data (Socrata) into a local SQLite file and
tags every billed entity with its county, ESLN council and public library system.

  python3 erate.py fetch          # full download (a few minutes) + remap
  python3 erate.py remap          # re-apply data/*.csv mappings only (no download)
  python3 erate.py status         # row counts and last refresh
  python3 erate.py check          # list entities whose county disagrees with the NYS ZIP list
  python3 erate.py fetch470cat    # re-pull only the Form 470 service categories, then remap

Datasets (opendata.usac.org):
  qdmp-ygft  FCC Form 471 FRN Status  -> requested ("Original" version) and committed ("Current")
  9s6i-myen  FCC Form 471 basic info  -> discount rates (C1/C2/voice), NSLP %, urban/rural per application
  jpiu-tj8h  FCC Forms 472 (BEAR) / 474 (SPI) invoice lines -> approved disbursements
  jp7a-89nd  FCC Form 470 basic info  -> competitive bidding filings
  7i5i-83qf  Supplemental Entity Information -> county, ZIP, entity type, parent system
  juva-r6g2  (data.ny.gov) NYS ZIP Codes - County FIPS cross-reference -> fallback county

Optional: set SOCRATA_APP_TOKEN in the environment for higher rate limits.
"""
import csv
import datetime as dt
import difflib
import os
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("ERATE_DB", os.path.join(HERE, "erate_ny.sqlite"))
DATA = os.path.join(HERE, "data")
BASE = "https://opendata.usac.org/resource"
PAGE = 50000

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS entities (
  ben TEXT PRIMARY KEY, name TEXT, entity_type TEXT,
  parent_name TEXT, parent_ben TEXT, parent_type TEXT,
  city TEXT, zip TEXT, county_raw TEXT, mailing_county TEXT,
  lat REAL, lon REAL,
  county TEXT, council TEXT, pls TEXT, region_source TEXT,
  state_lea_code TEXT, state_school_code TEXT, flags TEXT,
  c1_rate REAL, c2_rate REAL, urban_rural TEXT, students INTEGER, nslp_students INTEGER,
  system_kind TEXT, boces TEXT, nysed_district TEXT, usac_county TEXT, school_district TEXT, school_district_ben TEXT);
CREATE TABLE IF NOT EXISTS f470_cat (application_number TEXT, category TEXT,
  PRIMARY KEY (application_number, category));
CREATE TABLE IF NOT EXISTS f471 (
  application_number TEXT, version TEXT, funding_year INTEGER, ben TEXT, status TEXT,
  c1_discount REAL, c2_discount REAL, voice_discount REAL, nslp_pct REAL, urban TEXT,
  students INTEGER, nslp_students INTEGER, pre_discount REAL, requested REAL,
  PRIMARY KEY (application_number, version));
CREATE TABLE IF NOT EXISTS frn (
  frn TEXT, version TEXT, funding_year INTEGER, application_number TEXT,
  ben TEXT, org_name TEXT, entity_type TEXT, status TEXT,
  service_type TEXT, category TEXT, amount REAL, pre_discount REAL,
  dis_pct REAL, spin_name TEXT, authorized_disbursement REAL,
  PRIMARY KEY (frn, version));
CREATE TABLE IF NOT EXISTS invoices (
  line_num TEXT PRIMARY KEY, invoice_id TEXT, form TEXT, funding_year INTEGER,
  frn TEXT, ben TEXT, ben_name TEXT, applicant_type TEXT,
  service_type TEXT, category TEXT, requested REAL, approved REAL,
  received_date TEXT, spin_name TEXT);
CREATE TABLE IF NOT EXISTS f470 (
  application_number TEXT, version TEXT, funding_year INTEGER, ben TEXT,
  name TEXT, applicant_type TEXT, status TEXT, cat1 TEXT, cat2 TEXT,
  certified TEXT, PRIMARY KEY (application_number, version));
CREATE INDEX IF NOT EXISTS ix_frn_ben ON frn(ben, funding_year);
CREATE INDEX IF NOT EXISTS ix_inv_ben ON invoices(ben, funding_year);
CREATE INDEX IF NOT EXISTS ix_470_ben ON f470(ben, funding_year);
CREATE TABLE IF NOT EXISTS zip_county (zip TEXT, county TEXT, PRIMARY KEY (zip, county));
"""

# ESLN councils are independent of the public library systems; their own E-rate filings show
# under the council's name in the library-system breakdown.
COUNCIL_NAMES = {
    "CDLC": "Capital District Library Council",
    "CLRC": "Central New York Library Resources Council",
    "LILRC": "Long Island Library Resources Council",
    "METRO": "Metropolitan New York Library Council",
    "NNYLN": "Northern New York Library Network",
    "RRLC": "Rochester Regional Library Council",
    "SCRLC": "South Central Regional Library Council",
    "SENYLRC": "Southeastern New York Library Resources Council",
    "WNYLRC": "Western New York Library Resources Council",
}
INDEPENDENT_SPECIAL = "Independent (special library)"

C1_SERVICES = ("data transmission", "voice", "internet")


def category_from_service(s):
    s = (s or "").lower()
    if not s:
        return None
    return "Category 1" if any(k in s for k in C1_SERVICES) else "Category 2"


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


ENTITY_COLS_ADDED = ("state_lea_code TEXT", "state_school_code TEXT", "flags TEXT", "c1_rate REAL", "c2_rate REAL",
                     "urban_rural TEXT", "students INTEGER", "nslp_students INTEGER", "system_kind TEXT",
                     "boces TEXT", "nysed_district TEXT", "usac_county TEXT", "school_district TEXT", "school_district_ben TEXT")


def connect():
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    have = {r[1] for r in con.execute("PRAGMA table_info(entities)")}
    for col in ENTITY_COLS_ADDED:  # databases built before the BOCES/discount columns existed
        if col.split()[0] not in have:
            con.execute(f"ALTER TABLE entities ADD COLUMN {col}")
    return con


def pct100(v):
    """USAC gives rates as 0.9 in some datasets and 90 in others; store 0-100."""
    v = num(v)
    if v is None:
        return None
    return round(v * 100, 2) if v <= 1 else v


def soda(dataset, where, select=None):
    """Yield every row of a dataset matching `where`, paging by :id."""
    sess = requests.Session()
    tok = os.environ.get("SOCRATA_APP_TOKEN")
    if tok:
        sess.headers["X-App-Token"] = tok
    offset = 0
    while True:
        params = {"$where": where, "$limit": PAGE, "$offset": offset, "$order": ":id"}
        if select:
            params["$select"] = select
        for attempt in range(5):
            try:
                r = sess.get(f"{BASE}/{dataset}.json", params=params, timeout=300)
                r.raise_for_status()
                rows = r.json()
                break
            except Exception as e:  # network hiccup / throttling
                if attempt == 4:
                    raise
                wait = 10 * (attempt + 1)
                print(f"  {dataset}: {e} - retrying in {wait}s", flush=True)
                time.sleep(wait)
        if not rows:
            return
        yield from rows
        offset += len(rows)
        print(f"  {dataset}: {offset:,} rows", flush=True)
        if len(rows) < PAGE:
            return


def fetch_entities(con):
    print("Entities (7i5i-83qf)...")
    rows = []
    for r in soda("7i5i-83qf", "physical_state='NY'"):
        flags = "|".join(f for f in ENTITY_FLAGS if r.get(f) == "Yes")
        rows.append((r.get("entity_number"), r.get("entity_name"), r.get("entity_type"),
                     r.get("parent_entity_name"), r.get("parent_entity_number"), r.get("parent_entity_type"),
                     r.get("physical_city"), (r.get("physical_zipcode") or "")[:5],
                     r.get("physical_county"), r.get("mailing_county"),
                     num(r.get("latitude")), num(r.get("longitude")),
                     r.get("state_lea_code"), r.get("state_school_code"), flags,
                     pct100(r.get("category_one_discount_rate")), pct100(r.get("category_two_discount_rate")),
                     r.get("urban_rural_status"), num(r.get("number_of_full_time_students")),
                     num(r.get("number_of_nslp_students")),
                     # a library's E-rate discount comes from this school district (USAC); information only
                     r.get("main_library_branch_school_district_name"),
                     r.get("main_library_branch_school_district_number")))
    con.execute("DELETE FROM entities")
    con.executemany("INSERT OR REPLACE INTO entities (ben,name,entity_type,parent_name,parent_ben,parent_type,"
                    "city,zip,county_raw,mailing_county,lat,lon,state_lea_code,state_school_code,flags,"
                    "c1_rate,c2_rate,urban_rural,students,nslp_students,school_district,school_district_ben) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)


# Yes/No columns of the entity dataset kept (pipe-joined) in entities.flags
ENTITY_FLAGS = ("public_school_district", "private_school_district", "charter_school_district", "esa_school_district",
                "public_school", "private_school", "charter_school", "esa_school", "head_start", "juvenile_justice",
                "public_library", "private_library", "academic", "research", "tribal_school", "tribal_library")


def fetch_470_categories(con):
    """Many 470s leave the free-text category descriptions blank (so they'd vanish under a C1/C2
    filter). Take their categories from the 470 services-requested list (39tn-hjzv) instead."""
    apps = [r[0] for r in con.execute(
        "SELECT application_number FROM f470 GROUP BY application_number "
        "HAVING max(coalesce(cat1,'')) = '' AND max(coalesce(cat2,'')) = ''")]
    print(f"Form 470 service categories (39tn-hjzv) for {len(apps):,} 470s without category text...")
    rows = set()
    for i in range(0, len(apps), 200):
        chunk = apps[i:i + 200]
        where = "application_number in (" + ",".join(f"'{a}'" for a in chunk if a.isdigit()) + ")"
        for r in soda("39tn-hjzv", where, select="application_number, service_category"):
            if r.get("service_category"):
                rows.add((r["application_number"], r["service_category"]))
    con.execute("DELETE FROM f470_cat")
    con.executemany("INSERT OR IGNORE INTO f470_cat VALUES (?,?)", sorted(rows))
    print(f"  {len(rows):,} application/category pairs")


def fetch_471(con):
    """Form 471 applications: discount rates (C1, C2, voice), NSLP %, urban/rural, enrollment."""
    print("Form 471 applications / discount rates (9s6i-myen)...")
    rows = []
    for r in soda("9s6i-myen", "org_state='NY'"):
        rows.append((r.get("application_number"), r.get("form_version") or "Current", int(r.get("funding_year") or 0),
                     r.get("epc_organization_id"), r.get("form_471_status_name"),
                     pct100(r.get("c1_discount")), pct100(r.get("c2_discount")), pct100(r.get("c1_voice_discount")),
                     pct100(r.get("nslp_percentage")), r.get("is_urban"),
                     num(r.get("full_time_students")), num(r.get("total_eligible_nslp_students")),
                     num(r.get("pre_discount_eligible_amount")), num(r.get("funding_request_amount"))))
    con.execute("DELETE FROM f471")
    con.executemany("INSERT OR REPLACE INTO f471 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)


def fetch_frn(con):
    print("Form 471 FRNs (qdmp-ygft)...")
    rows = []
    for r in soda("qdmp-ygft", "state='NY'"):
        st = r.get("form_471_service_type_name")
        rows.append((r.get("funding_request_number"), r.get("form_version"), int(r.get("funding_year") or 0),
                     r.get("application_number"), r.get("ben"), r.get("organization_name"),
                     r.get("organization_entity_type_name"), r.get("form_471_frn_status_name"),
                     st, category_from_service(st), num(r.get("funding_commitment_request")),
                     num(r.get("total_pre_discount_costs")), num(r.get("dis_pct")),
                     r.get("spin_name"), num(r.get("total_authorized_disbursement"))))
    con.execute("DELETE FROM frn")
    con.executemany("INSERT OR REPLACE INTO frn VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)


def fetch_invoices(con):
    print("Form 472/474 invoice lines (jpiu-tj8h)...")
    rows = []
    for r in soda("jpiu-tj8h", "billed_entity_state='NY'"):
        form = "472" if (r.get("invoice_type") == "Applicant" or str(r.get("invoice_id", "")).startswith("BEAR")) else "474"
        cat = r.get("chosen_category_of_service") or category_from_service(r.get("service_type"))
        rows.append((r.get("inv_line_num"), r.get("invoice_id"), form, int(r.get("funding_year") or 0),
                     r.get("funding_request_number"), r.get("billed_entity_number"), r.get("billed_entity_name"),
                     r.get("applicant_type"), r.get("service_type"), cat,
                     num(r.get("requested_inv_line_amt")), num(r.get("approved_inv_line_amt")),
                     (r.get("inv_received_date") or "")[:10], r.get("inv_service_provider_name")))
    con.execute("DELETE FROM invoices")
    con.executemany("INSERT OR REPLACE INTO invoices VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)


def fetch_zip_county(con):
    """NYS ZIP -> county cross-reference (data.ny.gov juva-r6g2). Some ZIPs list several counties."""
    print("ZIP/county cross-reference (data.ny.gov juva-r6g2)...")
    r = requests.get("https://data.ny.gov/resource/juva-r6g2.json",
                     params={"$select": "zip_code,county", "$limit": 50000}, timeout=120)
    r.raise_for_status()
    rows = {((x.get("zip_code") or "")[:5], x.get("county")) for x in r.json() if x.get("zip_code") and x.get("county")}
    con.execute("DELETE FROM zip_county")
    con.executemany("INSERT OR IGNORE INTO zip_county VALUES (?,?)", sorted(rows))
    print(f"  {len(rows):,} ZIP/county pairs")


def fetch_470(con):
    print("Form 470 (jp7a-89nd)...")
    rows = []
    for r in soda("jp7a-89nd", "billed_entity_state='NY'"):
        rows.append((r.get("application_number"), r.get("form_version") or "Current",
                     int(r.get("funding_year") or 0), r.get("ben"), r.get("billed_entity_name"),
                     r.get("applicant_type"), r.get("f470_status"),
                     (r.get("category_one_description") or "")[:2000], (r.get("category_two_description") or "")[:2000],
                     (r.get("certified_datetime") or "")[:10]))
    con.execute("DELETE FROM f470")
    con.executemany("INSERT OR REPLACE INTO f470 VALUES (?,?,?,?,?,?,?,?,?,?)", rows)


# ---------------------------------------------------------------- region mapping

COUNTY_ALIASES = {
    "manhattan": "New York", "manahattan": "New York", "manhattean": "New York", "new york city": None,
    "brooklyn": "Kings", "king": "Kings", "bk": "Kings", "staten island": "Richmond",
    "duchess": "Dutchess", "saint lawrence": "St. Lawrence", "st lawrence": "St. Lawrence",
    "st. lawrence": "St. Lawrence", "jackson heights": "Queens", "buffalo": "Erie",
    "cooperstown": "Otsego",
}


def read_csv(name):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if any((v or "").strip() for v in r.values())]


def normalize_county(raw, valid):
    if not raw:
        return None
    s = re.sub(r"\s+", " ", raw.strip())
    s = re.sub(r"(?i)\s+county$", "", s)
    s = re.sub(r"(?i)^ny\s*-\s*", "", s)
    low = s.lower()
    if low in COUNTY_ALIASES:
        return COUNTY_ALIASES[low]
    for v in valid:
        if v.lower() == low:
            return v
    return None


# ---------------------------------------------------------------- schools -> BOCES
#
# Schools and school districts are not members of public library systems. Public school districts
# are components of a BOCES (NYSED report card list, data/nysed_districts.csv); their schools
# follow their district. A BOCES's own filings show under the BOCES's name. The Big 5 city
# districts are not BOCES components, so each shows under its own name; charter and nonpublic
# schools aren't BOCES components either and get their own buckets.

NYSED_COUNTY = {"Saint Lawrence": "St. Lawrence"}
BIG5 = {"14060001": "Buffalo City School District", "26160001": "Rochester City School District",
        "42180001": "Syracuse City School District", "66230001": "Yonkers Public Schools"}
NYC_DOE = "New York City Department of Education"
CHARTER = "Charter schools (no BOCES)"
NONPUBLIC = "Nonpublic schools (no BOCES)"
OTHER_SCHOOL = "Head Start and other school programs (no BOCES)"
OTHER_ORG = "Other organizations (not a library system or BOCES member)"
SCHOOL_TYPES = ("school", "school district")
LIBRARY_TYPES = ("library", "library system")
BOCES_NAME_RE = re.compile(r"boces|b\.o\.c\.e\.s|board of coop|cooperative educ|questar|\bcves\b|champlain valley ed|"
                           r"lhric|lower hudson regional|regional information cent|\bric\b|\bciti\b|\bboc\b|"
                           r"educational technology service|edutech|educational partnership|\bneric\b", re.I)
NYC_DOE_RE = re.compile(r"^(nyc|new york city)\b.*\b(doe|dept|department|board) (of )?ed|^nyc doe|"
                        r"^new york city (public schools|school district)", re.I)

CHARTER_RE = re.compile(r"\bcharter\b|\bkipp\b|success academ|achievement first|uncommon schools|democracy prep|"
                        r"great oaks|\bicahn\b|harlem children.?s zone|\bpromise academ", re.I)
HEAD_START_RE = re.compile(r"head ?start|early learn|early childhood|child (and family )?development|community action|"
                           r"\bopportunit(y|ies)\b|\bcap\b|family services|children.?s (aid|services)", re.I)
NONPUBLIC_RE = re.compile(r"diocese|catholic|parochial|yeshiva|yeshivah|talmud|torah|hebrew|jewish|\bmesivta|"
                          r"\bbais |\bbeth |lutheran|christian|seventh.day|islamic|\bquaker|friends (academy|seminary)|schechter", re.I)
# Words that make a district name into a school name ("Livingston Manor Elem School").
SCHOOL_WORDS_RE = re.compile(r"\b(elem(entary)?|el|middle|jr|sr|junior|senior|high|hs|ms|es|jshs|mshs|intermediate|"
                             r"primary|school|schools|sch|bldg|building|campus|k ?- ?12|k12)\b", re.I)
DISTRICT_NAME_RE = re.compile(r"\b(c?sd|ufsd|school district|sch(ool)? dist|central sch|union free|un fr|city sch|"
                              r"public schools?|csd|common sch|high sch|elem|middle|school)\b", re.I)

_STOP = {"central", "school", "schools", "district", "dist", "dst", "sch", "csd", "ufsd", "sd", "union", "free",
         "un", "fr", "schoo", "city", "cent", "ctrl", "cntrl", "consolidated", "common", "comn", "the", "of",
         "enlarged", "public", "cs", "ufd", "usd", "c", "s", "d", "u", "f", "inc", "county", "unif", "unified",
         "dpt", "dept", "and", "at"}
_ABBR = {"st": "saint", "mt": "mount", "e": "east", "w": "west", "n": "north", "no": "north", "so": "south",
         "ft": "fort", "pt": "port", "hts": "heights", "high": "hs", "ny": "newyork", "northern": "north",
         "southern": "south", "acad": "academy", "pk": "park", "cty": "city", "vly": "valley"}


def name_core(name):
    s = (name or "").lower().replace("new york", "newyork")
    s = re.sub(r"\(.*?(\)|$)", " ", s)  # NYSED truncates some names inside the parenthesis
    s = re.sub(r"[^a-z0-9]+", " ", s)
    toks = [_ABBR.get(t, t) for t in s.split()]
    # "Central Islip", "Union Springs", "Central Valley": a leading "central"/"union" is part of the name
    keep_first = len(toks) > 1 and toks[0] in ("central", "union", "city", "common")
    return " ".join(t for i, t in enumerate(toks)
                    if (i == 0 and keep_first) or t not in _STOP)


def load_nysed():
    boces = {r["boces_cd"]: r for r in read_csv("boces.csv")}
    patterns = [(re.compile(r["usac_name_pattern"], re.I), r["name"]) for r in boces.values() if r["usac_name_pattern"]]
    districts = {r["district_cd"]: r for r in read_csv("nysed_districts.csv")}
    schools = {r["entity_cd"]: r for r in read_csv("nysed_schools.csv")}
    for r in list(districts.values()) + list(schools.values()):
        r["county"] = NYSED_COUNTY.get(r["county"], r["county"])
    # Districts NYSED lists without a BOCES (tiny common school districts): use their county's usual BOCES.
    county_boces = defaultdict(Counter)
    for d in districts.values():
        if d["boces_cd"] in boces:
            county_boces[d["county"]][d["boces_cd"]] += 1
    for s in schools.values():  # districts missing from the BOCES table have no county; take it from the code
        if s["district_cd"] in districts and not districts[s["district_cd"]]["county"]:
            districts[s["district_cd"]]["county"] = s["county"]
    by_core, alias = defaultdict(list), defaultdict(list)
    for cd, d in districts.items():
        by_core[name_core(d["district_name"])].append(cd)
        if " AT " in d["district_name"]:  # "DELAWARE ACADEMY CSD AT DELHI" is also known as Delhi CSD
            alias[name_core(d["district_name"].split(" AT ", 1)[1])].append(cd)
    for k, v in alias.items():
        if k not in by_core:
            by_core[k] = v
    # Districts that have merged: USAC keeps the old names, NYSED lists only the new district.
    for r in read_csv("nysed_district_aliases.csv"):
        if r["district_cd"] in districts:
            by_core[name_core(r["old_name"])] = [r["district_cd"]]
    return boces, patterns, districts, schools, county_boces, by_core


def match_district(name, county, codes, districts, by_core):
    """NYSED district code for a USAC public school district, or (None, None)."""
    for v in codes:  # USAC's SED codes are sometimes another district's, so the county has to agree
        v = re.sub(r"\D", "", v or "")
        if len(v) == 12 and v[:8] in districts and districts[v[:8]]["county"] in (county, "", None):
            return v[:8], "sed_code"
    core = name_core(name)

    def pick(cands):
        cands = sorted(set(cands))
        if len(cands) > 1:
            cands = [c for c in cands if districts[c]["county"] == county] or cands
        if len(cands) > 1:  # "Glens Falls City SD" vs "Glens Falls Common SD"
            low = (name or "").lower()
            for word, rx in (("city", r"\bcity\b"), ("comn", r"\bcomm?o?n\b")):
                m = [c for c in cands if word in districts[c]["district_name"].lower().split()]
                if re.search(rx, low) and len(m) == 1:
                    return m[0]
            m = [c for c in cands if not re.search(r"\b(city|comn)\b", districts[c]["district_name"].lower())]
            if len(m) == 1:
                return m[0]
        return cands[0] if len(cands) == 1 else None

    cd = pick(by_core.get(core, []))
    if cd:
        return cd, "name"
    # same county: close spelling, or one name's words contained in the other's
    toks = set(core.split())
    if not toks:
        return None, None
    local = {k: [c for c in cds if districts[c]["county"] == county] for k, cds in by_core.items()}
    near = [cd for k, cds in local.items() for cd in cds if difflib.SequenceMatcher(None, core, k).ratio() >= 0.85]
    if not near:
        near = [cd for k, cds in local.items() for cd in cds if toks <= set(k.split()) or set(k.split()) <= toks]
    cd = pick(near)
    return (cd, "name_fuzzy") if cd else (None, None)


def assign_schools(ents, county_of):
    """ents: {ben: row dict}. Returns {ben: (pls, system_kind, boces, nysed_district, source)} for school-side entities."""
    boces, patterns, districts, schools, county_boces, by_core = load_nysed()
    if not districts:
        return {}
    bname = lambda cd: boces[cd]["name"] if cd in boces else None

    def county_fallback(county):
        c = county_boces.get(county)
        return bname(c.most_common(1)[0][0]) if c else None

    def from_district(cd, src, county):
        if cd in BIG5:
            return BIG5[cd], "big5", None, cd, src
        d = districts[cd]
        if d["boces_cd"] == "3090":
            return NYC_DOE, "nyc", None, cd, src
        b = bname(d["boces_cd"]) or county_fallback(d["county"] or county)
        return b, "boces", b, cd, src + ("" if d["boces_cd"] in boces else "+boces_county")

    out = {}

    def own(ben, depth=0):
        if ben in out:
            return out[ben]
        e = ents.get(ben)
        if not e or depth > 6:
            return None
        name, etype = e["name"] or "", (e["entity_type"] or "").lower()
        flags = set((e["flags"] or "").split("|"))
        county = county_of.get(ben)
        res = None
        if etype in LIBRARY_TYPES:
            pass
        elif BOCES_NAME_RE.search(name):  # the BOCES itself, or one of its sites/programs
            b = next((n for p, n in patterns if p.search(name)), None)
            if not b:
                parent = own(e["parent_ben"], depth + 1) if e["parent_ben"] else None
                b = parent[2] if parent and parent[1] == "boces" else county_fallback(county)
            res = (b, "boces", b, None, "boces_own") if b else None
        elif NYC_DOE_RE.search(name):
            res = (NYC_DOE, "nyc", None, None, "nyc_doe")
        else:
            code = re.sub(r"\D", "", e["state_school_code"] or "")
            if len(code) == 12 and code in schools:  # a NYSED-listed public or charter school
                s = schools[code]
                if s["charter"] or not s["district_cd"]:
                    res = (CHARTER, "charter", None, None, "sed_school_charter")
                elif s["district_cd"] in districts:
                    res = from_district(s["district_cd"], "sed_school", county)
            if not res and ("charter_school" in flags or "charter_school_district" in flags or CHARTER_RE.search(name)):
                res = (CHARTER, "charter", None, None, "charter")
            if not res and ("head_start" in flags or HEAD_START_RE.search(name)):
                res = (OTHER_SCHOOL, "other_school", None, None, "head_start")
            if not res and etype in SCHOOL_TYPES + ("consortium",) and NONPUBLIC_RE.search(name):
                res = (NONPUBLIC, "nonpublic", None, None, "nonpublic_name")
            if not res and etype == "school district" and "private_school_district" not in flags:
                cd, how = match_district(name, county, (e["state_school_code"], e["state_lea_code"]), districts, by_core)
                if cd:
                    res = from_district(cd, "district_" + how, county)
            # A school follows its district. USAC's parent is sometimes the BOCES or RIC that filed for
            # it (often not its own BOCES), so a school district never inherits, and a school only
            # inherits from a parent that is not a BOCES.
            if not res and e["parent_ben"] and e["parent_ben"] != ben and etype != "school district":
                p = own(e["parent_ben"], depth + 1)
                if p and not (etype in SCHOOL_TYPES and p[4] in ("boces_own", "parent_boces")):
                    res = p[:4] + ("parent_boces" if p[4] in ("boces_own", "parent_boces") else "parent",)
            if not res and ("private_school" in flags or "private_school_district" in flags or
                            (etype in SCHOOL_TYPES + ("consortium",) and NONPUBLIC_RE.search(name))):
                res = (NONPUBLIC, "nonpublic", None, None, "nonpublic")
            if not res and etype == "school" and "private_school" not in flags:
                # a school named for its district ("Livingston Manor Elem School"): same county, exact name only
                core = name_core(SCHOOL_WORDS_RE.sub(" ", name))
                cands = [c for c in by_core.get(core, []) if districts[c]["county"] == county] if core else []
                if len(set(cands)) == 1:
                    res = from_district(cands[0], "school_name", county)
            if not res and etype in SCHOOL_TYPES:
                if ("public_school_district" in flags or "public_school" in flags) and DISTRICT_NAME_RE.search(name):
                    if county in ("New York", "Kings", "Queens", "Bronx", "Richmond"):
                        res = (NYC_DOE, "nyc", None, None, "nyc_county")
                    else:
                        b = county_fallback(county)  # e.g. districts that have since merged
                        res = (b, "boces", b, None, "boces_county") if b else None
                if not res:
                    res = (OTHER_SCHOOL, "other_school", None, None, "other_school")
        out[ben] = res
        return res

    for ben in ents:
        own(ben)
    return {b: r for b, r in out.items() if r}


def remap(con):
    regions = {r["county"]: r for r in read_csv("county_regions.csv")}
    valid = list(regions)
    zip_over = {r["zip"].strip(): r for r in read_csv("zip_overrides.csv")}
    ben_over = {r["ben"].strip(): r for r in read_csv("ben_overrides.csv")}
    # Official member lists supplied by the library systems (any system can be added
    # to this file). A listed BEN belongs to that system whatever county it is in.
    # ESLN councils are independent 3Rs councils, not members of any public library system.
    councils = {r["ben"].strip(): r["council"].strip() for r in read_csv("esln_councils.csv") if (r.get("ben") or "").strip()}
    # Special, museum, research, state and tribal libraries: council members, not public library system members.
    specials = {r["ben"].strip() for r in read_csv("special_libraries.csv") if (r.get("ben") or "").strip()}
    members = {r["ben"].strip(): r["public_library_system"].strip()
               for r in read_csv("library_system_members.csv")
               if (r.get("ben") or "").strip() and (r.get("public_library_system") or "").strip()}
    # County as given in the NYSED (NYS Library) directory: the official record, so it beats USAC's address.
    member_county = {r["ben"].strip(): r["county"].strip() for r in read_csv("library_system_members.csv")
                     if (r.get("ben") or "").strip() and (r.get("county") or "").strip()}

    # Billed entities that file for NY but aren't registered with a NY address
    # (e.g. out-of-state charter networks) get a stub row so they can be overridden.
    con.execute("""INSERT OR IGNORE INTO entities (ben, name, entity_type)
        SELECT ben, max(org_name), max(entity_type) FROM frn WHERE ben IS NOT NULL GROUP BY ben
        UNION ALL SELECT ben, max(ben_name), max(applicant_type) FROM invoices WHERE ben IS NOT NULL GROUP BY ben
        UNION ALL SELECT ben, max(name), max(applicant_type) FROM f470 WHERE ben IS NOT NULL GROUP BY ben""")

    ents = con.execute("SELECT ben, zip, county_raw, mailing_county, city FROM entities").fetchall()
    # Learn ZIP -> county and city -> county from entities whose county is clean
    # (fills in junk values like "N/A" or blanks).
    zip_votes, city_votes = defaultdict(Counter), defaultdict(Counter)
    for ben, z, raw, _, city in ents:
        c = normalize_county(raw, valid)
        if c and z:
            zip_votes[z][c] += 1
        if c and city:
            city_votes[re.sub(r"\W+", " ", city).strip().lower()][c] += 1
    # Official ZIP -> county list. Where a ZIP crosses county lines, pick the county most
    # USAC entities in that ZIP report; if none do, the ZIP stays ambiguous.
    nys = defaultdict(list)
    for z, c in con.execute("SELECT zip, county FROM zip_county"):
        cc = normalize_county(c, valid)
        if cc:
            nys[z].append(cc)
    zip_county = {}
    for z in set(nys) | set(zip_votes):
        cands, votes = nys.get(z), zip_votes.get(z, Counter())
        if cands and len(cands) == 1:
            zip_county[z] = (cands[0], "zip")
        elif cands:
            best = [c for c, _ in votes.most_common() if c in cands]
            if best:
                zip_county[z] = (best[0], "zip_majority")
        elif votes:
            zip_county[z] = (votes.most_common(1)[0][0], "zip_majority")
    city_county = {k: v.most_common(1)[0][0] for k, v in city_votes.items()}

    county_of, src_of, usac_county = {}, {}, {}
    for ben, z, raw, mail, city in ents:
        src = "county"
        county = normalize_county(raw, valid)
        # USAC's county is free text and often wrong ("New York" for a Brooklyn school,
        # the town of Monroe typed as the county). If it isn't one of the counties the
        # NYS list gives for that ZIP, use the ZIP's county instead.
        # Unless the city backs up USAC's county, in which case the ZIP is the typo.
        ckey = re.sub(r"\W+", " ", city or "").strip().lower()
        if (county and z in nys and county not in nys[z] and z in zip_county
                and not (city_county.get(ckey) == county and city_votes[ckey][county] >= 2)):
            county, src = zip_county[z][0], "zip_corrected"
        if not county and z in zip_county:
            county, src = zip_county[z]
        if not county:
            county = normalize_county(mail, valid)
            src = "mailing" if county else "unmapped"
        if not county and city:
            county = city_county.get(re.sub(r"\W+", " ", city).strip().lower())
            src = "city" if county else "unmapped"
        usac_county[ben] = county  # from USAC's own address, before the directory or overrides
        if ben in member_county and member_county[ben] in valid:
            county, src = member_county[ben], "nysl_directory"
        if ben in ben_over and (ben_over[ben].get("county") or "").strip():
            county, src = ben_over[ben]["county"].strip(), "county_override"
        county_of[ben], src_of[ben] = county, src

    # Schools, districts and BOCES belong to a BOCES (or the Big 5 / charter / nonpublic buckets),
    # not to a public library system.
    cols = ("ben", "name", "entity_type", "parent_ben", "flags", "state_lea_code", "state_school_code")
    erows = {r[0]: dict(zip(cols, r)) for r in con.execute(f"SELECT {','.join(cols)} FROM entities")}
    school = assign_schools(erows, county_of)

    real_systems = {r["public_library_system"] for r in regions.values()} | set(members.values())
    updates = []
    for ben, z, raw, mail, city in ents:
        county, src = county_of[ben], src_of[ben]
        e = erows[ben]
        etype = (e["entity_type"] or "").lower()
        reg = regions.get(county, {})
        council, pls = reg.get("council"), reg.get("public_library_system")
        kind, boces, nysed_district = "library_system", None, None
        if (z in zip_over and zip_over[z].get("public_library_system")
                and (z not in nys or county in nys[z])):  # skip entities with a mistyped ZIP
            pls = zip_over[z]["public_library_system"]
            src += "+zip_override"
        if ben in school:
            pls, kind, boces, nysed_district, how = school[ben]
            src += "+" + how
        elif etype not in LIBRARY_TYPES and not re.search(r"librar", e["name"] or "", re.I) and \
                not (e["parent_ben"] in erows and (erows[e["parent_ben"]]["entity_type"] or "").lower() in LIBRARY_TYPES):
            pls, kind = OTHER_ORG, "other"
            src += "+other_org"
        if ben in members:
            pls, kind = members[ben], "library_system"
            src += "+member_list"
        elif kind == "library_system" and e["parent_ben"] in members and e["parent_ben"] != ben:
            pls = members[e["parent_ben"]]  # a branch or site of a listed member library
            src += "+member_parent"
        if ben in specials:
            pls, kind = INDEPENDENT_SPECIAL, "independent"
            src += "+special_library"
        if ben in councils:
            council = councils[ben]
            pls, kind = COUNCIL_NAMES.get(council, council), "council"
            src += "+esln_council"
        if ben in ben_over:
            o = ben_over[ben]
            council = (o.get("council") or "").strip() or council
            if (o.get("public_library_system") or "").strip():
                pls = o["public_library_system"].strip()
                kind = ("boces" if "BOCES" in pls else "library_system" if pls in real_systems else
                        {CHARTER: "charter", NONPUBLIC: "nonpublic", OTHER_SCHOOL: "other_school", NYC_DOE: "nyc",
                         OTHER_ORG: "other", INDEPENDENT_SPECIAL: "independent"}.get(pls, kind))
                boces = pls if kind == "boces" else None
            src += "+ben_override"
        updates.append((county or "Unmapped", council or "Unmapped", pls or "Unmapped", src,
                        kind, boces, nysed_district, usac_county.get(ben), ben))
    con.executemany("UPDATE entities SET county=?, council=?, pls=?, region_source=?, system_kind=?, boces=?, "
                    "nysed_district=?, usac_county=? WHERE ben=?", updates)
    build_rollups(con)
    con.execute("INSERT OR REPLACE INTO meta VALUES ('last_remap', ?)", (dt.datetime.now().isoformat(timespec="seconds"),))
    con.commit()
    n_un = sum(1 for u in updates if u[0] == "Unmapped")
    print(f"Mapped {len(updates):,} entities ({n_un} unmapped - add them to data/ben_overrides.csv)")


def build_rollups(con):
    """One row per FRN and per 470 so the dashboard never double counts versions.

    USAC publishes each FRN twice: version 'Original' = the amount as filed on the
    Form 471 (what was requested) and 'Current' = after review (Funded amount, or 0
    if Denied/Cancelled). FRNs not yet decided only have the Original row.
    """
    con.executescript("""
    DROP TABLE IF EXISTS frn_roll;
    CREATE TABLE frn_roll AS
    SELECT f.frn, max(f.funding_year) AS funding_year, max(f.ben) AS ben,
           max(f.application_number) AS application_number,
           max(f.service_type) AS service_type, max(f.category) AS category,
           max(f.spin_name) AS spin_name,
           coalesce(max(CASE WHEN f.version='Original' THEN f.amount END),
                    max(CASE WHEN f.version='Current' THEN f.amount END), 0) AS requested,
           coalesce(max(CASE WHEN f.version='Current' AND f.status='Funded' THEN f.amount END), 0) AS committed,
           coalesce(max(CASE WHEN f.version='Current' THEN f.status END), 'Pending') AS status,
           coalesce(max(f.authorized_disbursement), 0) AS frn_authorized_disbursement,
           coalesce(max(CASE WHEN f.version='Original' THEN f.pre_discount END),
                    max(CASE WHEN f.version='Current' THEN f.pre_discount END), 0) AS pre_discount,
           coalesce(max(CASE WHEN f.version='Current' THEN f.dis_pct END),
                    max(CASE WHEN f.version='Original' THEN f.dis_pct END)) AS dis_pct
    FROM frn f GROUP BY f.frn;
    CREATE INDEX ix_frn_roll ON frn_roll(ben, funding_year);

    DROP TABLE IF EXISTS f470_roll;
    CREATE TABLE f470_roll AS
    SELECT application_number, max(funding_year) AS funding_year, max(ben) AS ben,
           coalesce(max(CASE WHEN version='Current' THEN status END), max(status)) AS status,
           max(CASE WHEN cat1 <> '' OR application_number IN
                    (SELECT application_number FROM f470_cat WHERE category LIKE 'Category 1%') THEN 1 ELSE 0 END) AS has_c1,
           max(CASE WHEN cat2 <> '' OR application_number IN
                    (SELECT application_number FROM f470_cat WHERE category LIKE 'Category 2%') THEN 1 ELSE 0 END) AS has_c2
    FROM f470 GROUP BY application_number;
    CREATE INDEX ix_f470_roll ON f470_roll(ben, funding_year);

    -- one row per Form 471 application: the reviewed (Current) discount rates where USAC has them
    DROP TABLE IF EXISTS f471_roll;
    CREATE TABLE f471_roll AS
    SELECT application_number, max(funding_year) AS funding_year, max(ben) AS ben,
           coalesce(max(CASE WHEN version='Current' THEN status END), max(status)) AS status,
           coalesce(max(CASE WHEN version='Current' THEN c1_discount END), max(c1_discount)) AS c1_discount,
           coalesce(max(CASE WHEN version='Current' THEN c2_discount END), max(c2_discount)) AS c2_discount,
           coalesce(max(CASE WHEN version='Current' THEN voice_discount END), max(voice_discount)) AS voice_discount,
           coalesce(max(CASE WHEN version='Current' THEN nslp_pct END), max(nslp_pct)) AS nslp_pct,
           coalesce(max(CASE WHEN version='Current' THEN urban END), max(urban)) AS urban,
           coalesce(max(CASE WHEN version='Current' THEN students END), max(students)) AS students,
           coalesce(max(CASE WHEN version='Current' THEN nslp_students END), max(nslp_students)) AS nslp_students
    FROM f471 GROUP BY application_number;
    CREATE INDEX ix_f471_roll ON f471_roll(ben, funding_year);
    """)


def check(con):
    """Entities whose USAC county disagrees with the NYS ZIP list (remap moves them to the
    ZIP's county). Writes check_county_mismatches.csv for review; if a move is wrong,
    pin the entity in data/ben_overrides.csv."""
    valid = [r["county"] for r in read_csv("county_regions.csv")]
    nys = defaultdict(set)
    for z, c in con.execute("SELECT zip, county FROM zip_county"):
        nys[z].add(normalize_county(c, valid) or c)
    if not nys:
        print("No ZIP table yet - run: erate.py fetch")
        return
    out = []
    for ben, name, etype, city, z, raw, county, src in con.execute(
            "SELECT ben, name, entity_type, city, zip, county_raw, county, region_source FROM entities"):
        usac = normalize_county(raw, valid)
        if z in nys and usac and usac not in nys[z]:
            spent = con.execute("SELECT round(coalesce(sum(requested),0)) FROM frn_roll WHERE ben=?", (ben,)).fetchone()[0]
            out.append([ben, name, etype, city, z, raw, county, " / ".join(sorted(nys[z])), src, spent])
    regions = {r["county"]: r for r in read_csv("county_regions.csv")}
    out.sort(key=lambda r: -r[-1])
    path = os.path.join(HERE, "check_county_mismatches.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ben", "name", "entity_type", "city", "zip", "usac_county", "mapped_county",
                     "nys_zip_counties", "region_source", "requested_since_2017"])
        w.writerows(out)
    moved = sum(1 for r in out if regions.get(normalize_county(r[5], valid) or "", {}).get("council") != regions.get(r[6], {}).get("council"))
    print(f"{len(out)} entities where USAC's county disagrees with the NYS ZIP list ({moved} change council) -> {path}")
    for r in out[:15]:
        print(f"  {r[0]:>9} {r[1][:40]:40} {r[4]} usac={r[5]!s:12} -> {r[6]:12} ${r[9]:,.0f}")


def status(con):
    for t in ("entities", "frn", "invoices", "f470", "f471"):
        print(f"{t:10s} {con.execute(f'SELECT count(*) FROM {t}').fetchone()[0]:>10,}")
    for k, v in con.execute("SELECT key, value FROM meta"):
        print(f"{k}: {v}")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    con = connect()
    if cmd == "fetch":
        t0 = time.time()
        fetch_entities(con); con.commit()
        fetch_frn(con); con.commit()
        fetch_invoices(con); con.commit()
        fetch_470(con); con.commit()
        fetch_470_categories(con); con.commit()
        fetch_471(con); con.commit()
        fetch_zip_county(con); con.commit()
        con.execute("INSERT OR REPLACE INTO meta VALUES ('last_fetch', ?)", (dt.datetime.now().isoformat(timespec="seconds"),))
        remap(con)
        print(f"Done in {time.time() - t0:.0f}s -> {DB_PATH}")
    elif cmd == "fetch470cat":  # just the 470 category backfill + remap
        fetch_470_categories(con); con.commit()
        remap(con)
    elif cmd == "check":
        check(con)
    elif cmd == "remap":
        remap(con)
    elif cmd == "status":
        status(con)
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
