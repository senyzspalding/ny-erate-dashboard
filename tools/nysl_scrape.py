"""Scrape the NYS Library's "Find Your Public Library" directory (all pages) into a CSV.

  python3 tools/nysl_scrape.py data/nysl_libraries.csv bundle.pem

nysl.nysed.gov doesn't send its intermediate certificate, so curl needs a CA bundle that includes it:
  curl -o inter.crt http://secure.globalsign.com/cacert/gsgccr46ovtlsca2025.crt
  openssl x509 -inform der -in inter.crt -out inter.pem
  cat /etc/ssl/certs/ca-certificates.crt inter.pem > bundle.pem
(The intermediate's URL is in the site certificate's Authority Information Access field.)
Then: python3 tools/nysl_match.py data/nysl_libraries.csv erate_ny.sqlite matches.csv  and review matches.csv.
"""
import csv, html, re, subprocess, sys, time

OUT, BUNDLE = sys.argv[1], sys.argv[2]
rows = []
for p in range(0, 90):
    h = subprocess.run(["curl", "-sS", "-m", "60", "--cacert", BUNDLE, "-A", "Mozilla/5.0",
                        f"https://nysl.nysed.gov/find-your-public-library?page={p}"],
                       capture_output=True, text=True, check=True).stdout
    sec = h[h.find('<div class="view-content">'):] if '<div class="view-content">' in h else ""
    items = [b.split("</span>")[0] for b in sec.split('<div class="views-row">')[1:]]
    before = len(rows)
    for it in items:
        m = re.search(r"<h3>(?:<a href=\"([^\"]*)\">)?(.*?)(?:</a>)?</h3>", it, re.S)
        url, name = (m.group(1) or "", html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()) if m else ("", "")
        def g(k):
            mm = re.search(rf"<strong>{k}:</strong>\s*(.*?)\s*<br", it, re.S)
            return html.unescape(re.sub(r"<[^>]+>", "", mm.group(1))).strip() if mm else ""
        rec = [name, url, g("Address"), g("County"), g("Library Type"), g("Library System"), g("School District")]
        if rec not in rows:
            rows.append(rec)
    if len(rows) == before:  # past the last page (the site repeats it)
        break
    time.sleep(0.3)
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["name", "url", "address", "county", "library_type", "library_system", "school_district"])
    w.writerows(rows)
print(len(rows), "libraries,", p, "pages")
