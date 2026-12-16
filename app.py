#!/usr/bin/env python3
"""NY E-rate dashboard - Flask app over the SQLite file built by erate.py.

  python3 app.py                    # http://0.0.0.0:8470
  ERATE_PORT=9000 python3 app.py
  ERATE_DEFAULT_ORG="<library system or council name>" python3 app.py   # default view = its own filings
"""
import csv
import io
import os
import re
import sqlite3

from flask import Flask, Response, abort, g, jsonify, render_template, request

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("ERATE_DB", os.path.join(HERE, "erate_ny.sqlite"))

app = Flask(__name__)

GROUPS = {
    "council": "e.council",
    "pls": "e.pls",
    "county": "e.county",
    "type": "e.entity_type",
    "entity": "e.ben",
}


def db():
    if "db" not in g:
        g.db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


def filters():
    """Build WHERE clauses from query args. Returns (entity_sql, entity_params, fy_from, fy_to, cat)."""
    a = request.args
    where, params = ["1=1"], []
    for arg, col in (("council", "e.council"), ("pls", "e.pls"), ("county", "e.county")):
        vals = [v for v in a.getlist(arg) if v]
        if vals:
            where.append(f"{col} IN ({','.join('?' * len(vals))})")
            params += vals
    types = [v for v in a.getlist("type") if v]
    if types:
        where.append(f"e.entity_type IN ({','.join('?' * len(types))})")
        params += types
    q = (a.get("q") or "").strip()
    if q:
        where.append("(e.name LIKE ? OR e.ben = ? OR e.city LIKE ?)")
        params += [f"%{q}%", q, f"%{q}%"]
    fy_from = int(a.get("fy_from") or 2017)
    fy_to = int(a.get("fy_to") or 2100)
    cat = a.get("cat") or ""
    return " AND ".join(where), params, fy_from, fy_to, cat


def rollup(group_expr):
    ew, ep, fy_from, fy_to, cat = filters()
    cat_frn = "AND f.category = ?" if cat else ""
    cat_inv = "AND i.category = ?" if cat else ""
    cat_470 = {"Category 1": "AND x.has_c1 = 1", "Category 2": "AND x.has_c2 = 1"}.get(cat, "")
    c = [cat] if cat else []
    sql = f"""
    WITH ents AS (SELECT e.ben, {group_expr} AS grp FROM entities e WHERE {ew}),
    r AS (
      SELECT ents.grp, ents.ben, f.requested, f.committed, 0 AS d472, 0 AS d474, 1 AS frns,
             CASE WHEN f.status='Pending' THEN f.requested ELSE 0 END AS pending, 0 AS f470s,
             CASE WHEN f.pre_discount > 0 THEN f.requested ELSE 0 END AS req_disc, f.pre_discount AS pre_discount
        FROM frn_roll f JOIN ents ON ents.ben = f.ben
       WHERE f.funding_year BETWEEN ? AND ? {cat_frn}
      UNION ALL
      SELECT ents.grp, ents.ben, 0, 0,
             CASE WHEN i.form='472' THEN i.approved ELSE 0 END,
             CASE WHEN i.form='474' THEN i.approved ELSE 0 END, 0, 0, 0, 0, 0
        FROM invoices i JOIN ents ON ents.ben = i.ben
       WHERE i.funding_year BETWEEN ? AND ? {cat_inv}
      UNION ALL
      SELECT ents.grp, ents.ben, 0, 0, 0, 0, 0, 0, 1, 0, 0
        FROM f470_roll x JOIN ents ON ents.ben = x.ben
       WHERE x.funding_year BETWEEN ? AND ? AND x.status <> 'Canceled' {cat_470}
    )
    SELECT grp, sum(requested) requested, sum(committed) committed, sum(pending) pending,
           sum(req_disc) req_disc, sum(pre_discount) pre_discount,
           -- dollar-weighted average discount: requested E-rate share / pre-discount cost
           CASE WHEN sum(pre_discount) > 0 THEN 100.0 * sum(req_disc) / sum(pre_discount) END avg_discount,
           sum(d472) disbursed_472, sum(d474) disbursed_474, sum(d472 + d474) disbursed,
           sum(frns) frns, sum(f470s) f470s,
           count(DISTINCT ben) orgs,                       -- organizations (BENs) with activity in this group
           count(DISTINCT CASE WHEN frns = 1 THEN ben END) orgs_requesting
      FROM r GROUP BY grp ORDER BY requested DESC"""
    params = ep + [fy_from, fy_to] + c + [fy_from, fy_to] + c + [fy_from, fy_to]
    return [dict(row) for row in db().execute(sql, params)]


@app.route("/")
def index():
    return render_template("index.html", default_org=os.environ.get("ERATE_DEFAULT_ORG", ""))


@app.route("/api/meta")
def meta():
    d = db()
    m = {k: v for k, v in d.execute("SELECT key, value FROM meta")}
    return jsonify(
        last_fetch=m.get("last_fetch"),
        years=[r[0] for r in d.execute(
            "SELECT DISTINCT funding_year FROM frn_roll UNION SELECT DISTINCT funding_year FROM f470_roll ORDER BY 1")],
        councils=[r[0] for r in d.execute("SELECT DISTINCT council FROM entities ORDER BY 1")],
        systems=[r[0] for r in d.execute("SELECT DISTINCT pls FROM entities ORDER BY 1")],
        counties=[r[0] for r in d.execute("SELECT DISTINCT county FROM entities ORDER BY 1")],
        types=[r[0] for r in d.execute("SELECT DISTINCT entity_type FROM entities WHERE entity_type IS NOT NULL ORDER BY 1")],
        # the councils' own names as they appear in the library-system field (from data/esln_councils.csv)
        council_orgs=[r[0] for r in d.execute(
            "SELECT DISTINCT pls FROM entities WHERE region_source LIKE '%esln_council%' ORDER BY 1")],
        # what each name in the library-system / BOCES field is: library_system, boces, council, big5,
        # nyc, charter, nonpublic, other_school, independent, other
        system_kinds={r[0]: r[1] for r in d.execute(
            "SELECT pls, max(system_kind) FROM entities WHERE pls IS NOT NULL GROUP BY pls")},
    )


@app.route("/api/summary")
def summary():
    group = request.args.get("group", "council")
    if group not in GROUPS:
        abort(400)
    return jsonify(rows=summary_rows(group))


def summary_rows(group):
    rows = rollup(GROUPS[group])
    if group == "entity":
        bens = [r["grp"] for r in rows]
        info = {}
        for i in range(0, len(bens), 900):
            chunk = bens[i:i + 900]
            for e in db().execute(
                    f"SELECT ben, name, entity_type, city, county, council, pls, boces, system_kind, "
                    f"c1_rate, c2_rate, school_district, school_district_ben FROM entities WHERE ben IN ({','.join('?' * len(chunk))})", chunk):
                info[e["ben"]] = dict(e)
        # discount rates from the entity's latest Form 471 in the selected years (else USAC's current rate)
        _, _, fy_from, fy_to, _ = filters()
        latest = {}
        for i in range(0, len(bens), 900):
            chunk = bens[i:i + 900]
            for a in db().execute(
                    f"SELECT ben, funding_year, c1_discount, c2_discount FROM f471_roll WHERE ben IN "
                    f"({','.join('?' * len(chunk))}) AND funding_year BETWEEN ? AND ? "
                    f"AND c1_discount IS NOT NULL ORDER BY funding_year", chunk + [fy_from, fy_to]):
                latest[a["ben"]] = a
        for b, a in latest.items():
            if b in info:
                info[b].update(c1_rate=a["c1_discount"], c2_rate=a["c2_discount"], rate_fy=a["funding_year"])
        for r in rows:
            r.update({k: v for k, v in info.get(r["grp"], {}).items() if k != "ben"})
            r["ben"] = r["grp"]
    return [r for r in rows if r["requested"] or r["disbursed"] or r["f470s"]]


@app.route("/api/trend")
def trend():
    return jsonify(rows=by_year())


def by_year():
    ew, ep, fy_from, fy_to, cat = filters()
    cat_frn = "AND f.category = ?" if cat else ""
    cat_inv = "AND i.category = ?" if cat else ""
    c = [cat] if cat else []
    sql = f"""
    WITH ents AS (SELECT e.ben FROM entities e WHERE {ew}),
    r AS (
      SELECT f.funding_year fy, f.requested, f.committed, 0 AS d472, 0 AS d474
        FROM frn_roll f JOIN ents ON ents.ben = f.ben WHERE f.funding_year BETWEEN ? AND ? {cat_frn}
      UNION ALL
      SELECT i.funding_year, 0, 0, CASE WHEN i.form='472' THEN i.approved ELSE 0 END,
             CASE WHEN i.form='474' THEN i.approved ELSE 0 END
        FROM invoices i JOIN ents ON ents.ben = i.ben WHERE i.funding_year BETWEEN ? AND ? {cat_inv})
    SELECT fy, sum(requested) requested, sum(committed) committed,
           sum(d472) disbursed_472, sum(d474) disbursed_474, sum(d472 + d474) disbursed
      FROM r GROUP BY fy ORDER BY fy"""
    return [dict(r) for r in db().execute(sql, ep + [fy_from, fy_to] + c + [fy_from, fy_to] + c)]


@app.route("/api/entity/<ben>")
def entity(ben):
    d = db()
    e = d.execute("SELECT * FROM entities WHERE ben = ?", (ben,)).fetchone()
    if not e:
        abort(404)
    _, _, fy_from, fy_to, cat = filters()
    cat_sql, c = ("AND category = ?", [cat]) if cat else ("", [])
    frns = d.execute(f"""
        SELECT f.frn, f.funding_year, f.application_number, f.service_type, f.category, f.spin_name, f.status,
               f.requested, f.committed, f.pre_discount, f.dis_pct,
               coalesce(sum(CASE WHEN i.form='472' THEN i.approved END), 0) disbursed_472,
               coalesce(sum(CASE WHEN i.form='474' THEN i.approved END), 0) disbursed_474
          FROM frn_roll f LEFT JOIN invoices i ON i.frn = f.frn
         WHERE f.ben = ? AND f.funding_year BETWEEN ? AND ? {cat_sql.replace('category', 'f.category')}
         GROUP BY f.frn ORDER BY f.funding_year DESC, f.requested DESC""",
                     [ben, fy_from, fy_to] + c).fetchall()
    # categories from f470_roll: the description text, or the services-requested list when that's blank
    f470s = d.execute("""SELECT x.application_number, x.funding_year, x.status, max(f.certified) certified,
                                x.has_c1 cat1, x.has_c2 cat2
                           FROM f470_roll x JOIN f470 f USING (application_number)
                          WHERE x.ben = ? AND x.funding_year BETWEEN ? AND ?
                          GROUP BY x.application_number ORDER BY x.funding_year DESC""",
                      (ben, fy_from, fy_to)).fetchall()
    discounts = d.execute("""SELECT funding_year, application_number, status, c1_discount, c2_discount,
                                    voice_discount, nslp_pct, urban, students, nslp_students
                               FROM f471_roll WHERE ben = ? AND funding_year BETWEEN ? AND ?
                              ORDER BY funding_year DESC, application_number""", (ben, fy_from, fy_to)).fetchall()
    members = d.execute("""SELECT ben, name, entity_type, city FROM entities
                            WHERE parent_ben = ? ORDER BY name""", (ben,)).fetchall()
    return jsonify(entity=dict(e), frns=[dict(r) for r in frns], f470s=[dict(r) for r in f470s],
                   discounts=[dict(r) for r in discounts], members=[dict(r) for r in members])


@app.route("/export.csv")
def export():
    group = request.args.get("group", "council")
    if group not in GROUPS:
        abort(400)
    rows = summary_rows(group)
    buf = io.StringIO()
    cols = (["ben", "name", "entity_type", "city", "county", "council", "pls", "c1_rate", "c2_rate", "rate_fy",
             "discount_school_district", "discount_school_district_ben"]
            if group == "entity" else ["grp"]) + \
        ["orgs", "requested", "committed", "pending", "disbursed_472", "disbursed_474", "disbursed", "frns", "f470s",
         "pre_discount", "avg_discount"]
    for r in rows:  # a library's discount comes from this school district (USAC); information only
        sd = r.get("school_district") or ""
        if sd.isupper():  # "HIGHLAND CENTRAL SCHOOL DISTRICT" -> "Highland Central School District"
            sd = re.sub(r"\b[a-z]", lambda m: m.group().upper(), sd.lower())
        r["discount_school_district"], r["discount_school_district_ben"] = sd, r.get("school_district_ben") or ""
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows({k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()} for r in rows)
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=ny_erate_by_{group}.csv"})


if __name__ == "__main__":
    app.run(host=os.environ.get("ERATE_HOST", "127.0.0.1"), port=int(os.environ.get("ERATE_PORT", 8470)))
