# NY E-rate Dashboard

Self-hosted dashboard for New York E-rate funding: what was **requested** (FCC Form 471),
what was **committed**, and what was actually **disbursed** (FCC Forms 472 BEAR and 474 SPI),
rolled up by **ESLN council**, **public library system**, county, entity type and individual entity.
Form 470 (competitive bidding) filings are counted alongside.

![Statewide overview by ESLN council region](docs/screenshots/overview.png)

| Libraries by public library system | Libraries by entity |
|---|---|
| ![Libraries by library system](docs/screenshots/library-systems.png) | ![Libraries by entity](docs/screenshots/entities.png) |

## Install (Ubuntu)

```bash
cd 2026-12-e-rate-dashboard
chmod +x install.sh
./install.sh
```

This creates a Python venv, does the first download from USAC (about 2–5 minutes, ~250k rows,
~150 MB SQLite), and installs three systemd units:

| Unit | What it does |
|---|---|
| `erate-dashboard.service` | gunicorn on **127.0.0.1:8470** (local only; Apache fronts it) |
| `erate-refresh.timer` | runs `erate.py fetch` every Sunday 3:17 AM |
| `erate-refresh.service` | the refresh job (`sudo systemctl start erate-refresh` to run it now) |

Manual use without systemd:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python erate.py fetch     # download + map
.venv/bin/python app.py             # http://127.0.0.1:8470
```

## Where the numbers come from (USAC Open Data)

| Measure | Dataset | Notes |
|---|---|---|
| Requested | `qdmp-ygft` FRN Status, version **Original** | amount as filed on the 471 |
| Committed | `qdmp-ygft` FRN Status, version **Current**, status Funded | after USAC review; 0 if denied/cancelled |
| Pending | Original amount on FRNs with no decision yet | |
| Disbursed 472 | `jpiu-tj8h` invoice lines, Applicant (BEAR) | approved line amounts |
| Disbursed 474 | `jpiu-tj8h` invoice lines, Service Provider (SPI) | approved line amounts |
| 470s | `jp7a-89nd` Form 470 basic info | one per application, cancelled excluded |
| Discount rates | `9s6i-myen` Form 471 basic info | C1/C2/voice discount, NSLP %, urban/rural, students per application |
| Average discount | `qdmp-ygft` | requested ÷ pre-discount cost of the same FRNs (dollar-weighted); each FRN's `dis_pct` is in the entity view |
| County / parent | `7i5i-83qf` Supplemental Entity Information | |
| ZIP → county | data.ny.gov `juva-r6g2` NYS ZIP Codes–County FIPS cross-reference | fallback + error check |

Funding requests are FY2017+ (that's what USAC publishes in the FRN dataset). Invoices go further
back, so set the year filter earlier if you want disbursements only.

Note: dollar amounts live on the **471**, not the 470 — the 470 only describes the services being bid.

## How regions are assigned

Money is attributed to the **billed entity** (the organization that filed the 471/invoiced). A consortium
such as a BOCES or a library system filing for members is counted where the consortium is.

1. `data/ben_overrides.csv` — per-entity fix (wins over everything)
2. `data/esln_councils.csv` — the nine ESLN councils' own BENs. Councils are independent, not
   members of a public library system, so in the library-system breakdown each shows under its own
   full name.
   `data/special_libraries.csv` — museum, research, medical, state and tribal libraries that file
   for E-rate. They're council members but not public library system members, so they show under
   "Independent (special library)". Add or remove BENs here.
3. `data/library_system_members.csv` — member libraries of all 23 public library systems: the RCLS list from
   RCLS plus every library in the NYS Library's (NYSED) "Find Your Public Library" directory
   (https://nysl.nysed.gov/find-your-public-library, retrieved 2026-12-11), which is treated as the official record of
   membership: a library's system and county both come from the directory (`county` column), ahead of USAC's address (`data/nysl_libraries.csv`,
   762 libraries), matched to its USAC BEN(s). Each row's `source` column says where it came from. A listed BEN goes to that system regardless of county, and a
   library whose USAC parent is listed follows its parent. Rebuild with `tools/nysl_scrape.py` + `tools/nysl_match.py`.
   Where the directory and USAC disagree is listed in `reports/nysed_vs_erate.md` (`tools/nysed_vs_erate.py`).
3a. **Schools → BOCES.** Schools and school districts are not public library system members. The reverse holds too:
    a public library is never tied to a school, school district or BOCES, including school-district public libraries
    (e.g. Watkins Glen, Chappaqua). The NYS Library directory's "School District" field is kept in the data but not used.
    The details view shows the school district USAC ties a library to (it sets the library's discount) for information.
   `data/nysed_districts.csv` (NYSED School Report Card database, "BOCES and N/RC" table) gives every
   public school district's BOCES; `data/boces.csv` has the 37 BOCES' display names and the name patterns
   that recognize a BOCES's own entities in USAC. A USAC district is matched to NYSED by its SED code
   (when the county agrees), else by name within its county. Schools follow their district (by SED code
   or USAC parent; a parent that is a BOCES/RIC is ignored because it's often another region's BOCES).
   A BOCES's own filings show under the BOCES. Not BOCES components, so shown separately: the Big 5
   city districts (each by name; NYC as "New York City Department of Education"), "Charter schools",
   "Nonpublic schools", "Head Start and other school programs". Other non-library organizations go to
   "Other organizations". To refresh the NYSED list: see `tools/nysed_boces.py`.
4. USAC county → `data/county_regions.csv` (NYS Library's official council and system county lists).
   USAC's county is free text and often wrong (NYC schools that say "New York" when they're in
   Brooklyn, Kiryas Joel saying "Monroe"). If it isn't one of the counties the NYS ZIP list gives
   for that ZIP, the ZIP's county is used instead (source `zip_corrected`). The exception is when
   other entities in the same city agree with USAC; then the ZIP is treated as the typo.
5. If USAC's county is blank/junk: the NYS ZIP list (for ZIPs crossing county lines, whichever of
   its counties most USAC entities in that ZIP report), then mailing county, then city
6. `data/zip_overrides.csv` — Ulster County is split between Mid-Hudson and Ramapo Catskill.
   The ZIPs of RCLS's Ulster members (Cragsmoor, Ellenville, Gardiner, Wallkill) and the
   Town of Wawarsing are set to RCLS, so schools in those areas follow too.

After editing any CSV: `.venv/bin/python erate.py remap` (no re-download needed).
`erate.py status` shows row counts and refresh times.
`erate.py check` writes `check_county_mismatches.csv`: every entity whose USAC county disagrees with
its ZIP, what it was moved to, and how much it has requested. Pin any wrong move in `ben_overrides.csv`.

## Using the dashboard

- Filters: funding years, Category 1/2, council, library system, county, billed entity type, search.
- **Libraries only** limits to Library and Library System billed entities.
- Click a row or bar to drill: council → library systems → counties → entities → entity detail
  (every FRN with requested/committed/472/474, its 470s, and USAC member entities).
- The default view is every council for the current funding year. Set `ERATE_DEFAULT_ORG` (Environment= in
  `erate-dashboard.service`) to a library system or council name to open on that organization's own filings instead.
- Filter state is in the URL hash, so a view can be bookmarked or shared.
- **Export CSV** downloads the current table.

Set `SOCRATA_APP_TOKEN` in `erate-refresh.service` (Environment=) if USAC starts throttling.

## Publishing behind Apache (office-only)

`deploy/erate.example.org.conf` is a template vhost: replace `erate.example.org`, `www.example.org`,
`__SERVER_PRIVATE_IP__`, `__OFFICE_IP__` and `__OFFICE_IP_REGEX__` (the office IP with dots escaped)
with your own values. Anyone not coming from the office IP is redirected to your main site, and office
traffic is proxied to gunicorn. The only difference on port 80 is that `/.well-known/acme-challenge/`
is let through, so Let's Encrypt can validate and renewals keep working.

```bash
# 0. DNS: erate.example.org -> this server's public IP
# 1. Install the app (code outside the web root)
sudo mkdir -p /opt/erate-dashboard && sudo chown $USER: /opt/erate-dashboard
cp -r /path/to/2026-12-e-rate-dashboard/* /opt/erate-dashboard/
cd /opt/erate-dashboard && ./install.sh

# 2. Apache modules + challenge folder
sudo a2enmod rewrite proxy proxy_http headers ssl
sudo mkdir -p /etc/letsencrypt/webroot/.well-known/acme-challenge

# 3. Certificate first: enable only the :80 block, get the cert, then enable the full file
sudo cp deploy/erate.example.org.conf /etc/apache2/sites-available/
sudo sed -n '1,/^<\/VirtualHost>/p' deploy/erate.example.org.conf | sudo tee /etc/apache2/sites-available/erate-bootstrap.conf >/dev/null
sudo a2ensite erate-bootstrap && sudo systemctl reload apache2
sudo certbot certonly --webroot -w /etc/letsencrypt/webroot -d erate.example.org
sudo a2dissite erate-bootstrap && sudo rm /etc/apache2/sites-available/erate-bootstrap.conf
sudo a2ensite erate.example.org && sudo apache2ctl configtest && sudo systemctl reload apache2

# 4. Check renewal works through the IP lock
sudo certbot renew --dry-run --cert-name erate.example.org
```

## License

MIT. See [LICENSE](LICENSE). Data comes from USAC Open Data, data.ny.gov and NYSED public sources.
