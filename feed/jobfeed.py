#!/usr/bin/env python3
"""Pull live postings from company job boards (Greenhouse, Lever, Ashby, BambooHR, Workday, UltiPro) and the job APIs,
keep roles that match your search settings (feed/search.json), drop anything already in the CRM,
and write feed/candidates.json for your AI to grade, write cover letters for, and import.

Usage: python3 feed/jobfeed.py [--out feed/candidates.json]
Judgment (fit grade, flags, cover letter) is done by your AI afterwards, not here."""
import argparse, html, json, os, re, sqlite3, sys, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import apiusage

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
UA = {"User-Agent": "Gethired-jobfeed/1.0 (personal job search)"}

import search_settings as SS   # your titles, places and work setup (feed/search.json)
EXCLUDE_TEXT = SS.EXCLUDE_TEXT or re.compile(r"$^")
MAX_AGE_DAYS = SS.MAX_AGE_DAYS

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def text(h):
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>", "\n", html.unescape(h or ""))
    h = re.sub(r"(?i)<li[^>]*>", "- ", h); h = re.sub(r"<[^>]+>", "", h)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(h)).strip()

def greenhouse(co):
    d = get("https://boards-api.greenhouse.io/v1/boards/%s/jobs?content=true" % co["slug"])
    for j in d.get("jobs", []):
        yield {"source_id": "gh:%s:%s" % (co["slug"], j["id"]), "role": j["title"].strip(),
               "location": (j.get("location") or {}).get("name", ""), "posting_url": j.get("absolute_url"),
               "posting_text": text(j.get("content")), "updated": j.get("updated_at"), "posted_at": (j.get("first_published") or "")[:10], "comp_posted": ""}

def lever(co):
    for j in get("https://api.lever.co/v0/postings/%s?mode=json" % co["slug"]):
        cats = j.get("categories") or {}
        body = text(j.get("description", "")) + "\n\n" + "\n\n".join(
            "%s\n%s" % (l.get("text", ""), text(l.get("content", ""))) for l in j.get("lists", [])) + "\n\n" + text(j.get("additional", ""))
        sr = j.get("salaryRange") or {}
        comp = ("%s %s-%s %s" % (sr.get("currency", ""), sr.get("min", ""), sr.get("max", ""), sr.get("interval", ""))).strip() if sr else ""
        yield {"source_id": "lv:%s:%s" % (co["slug"], j["id"]), "role": j["text"].strip(),
               "location": ", ".join(filter(None, [cats.get("location", "")] + (cats.get("allLocations") or []))) + (" (%s)" % j["workplaceType"] if j.get("workplaceType") else ""),
               "posting_url": j.get("hostedUrl"), "posting_text": body, "updated": j.get("createdAt"),
               "posted_at": (__import__("datetime").datetime.utcfromtimestamp(j["createdAt"] / 1000).strftime("%Y-%m-%d") if j.get("createdAt") else ""), "comp_posted": comp}

def ashby(co):
    d = get("https://api.ashbyhq.com/posting-api/job-board/%s?includeCompensation=true" % co["slug"])
    for j in d.get("jobs", []):
        if j.get("isListed") is False: continue
        locs = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        addr = ((j.get("address") or {}).get("postalAddress") or {})
        loc = ", ".join(filter(None, locs + [addr.get("addressRegion", ""), addr.get("addressCountry", "")]))
        if j.get("isRemote"): loc += " (Remote)"
        if j.get("workplaceType"): loc += " [%s]" % j["workplaceType"]
        comp = (j.get("compensation") or {}).get("compensationTierSummary") or ""
        yield {"source_id": "ab:%s:%s" % (co["slug"], j["id"]), "role": j["title"].strip(), "location": loc,
               "posting_url": j.get("jobUrl"), "posting_text": j.get("descriptionPlain") or text(j.get("descriptionHtml")),
               "updated": j.get("publishedAt"), "posted_at": (j.get("publishedAt") or "")[:10], "comp_posted": comp}

# ---------- BambooHR / Workday / UltiPro (added Dec 15, 2026 for MSPs & distributors) ----------
def _req(url, data=None, accept="application/json"):
    h = dict(UA, **{"Accept": accept})
    if data is not None: h["Content-Type"] = "application/json; charset=utf-8"
    with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h), timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def bamboohr(co):
    base = "https://%s.bamboohr.com/careers" % co["slug"]
    for j in json.loads(_req(base + "/list")).get("result", []):
        title = (j.get("jobOpeningName") or "").strip()
        loc = ", ".join(filter(None, [(j.get("location") or {}).get("city"), (j.get("location") or {}).get("state")])) + (" (Remote)" if j.get("isRemote") else "")
        row = {"source_id": "bh:%s:%s" % (co["slug"], j["id"]), "role": title, "location": loc, "posting_url": "%s/%s" % (base, j["id"]), "posting_text": "", "comp_posted": "", "posted_at": ""}
        if SS.title_ok(title):   # only open full details for titles in your search
            try:
                jo = json.loads(_req("%s/%s/detail" % (base, j["id"]))).get("result", {}).get("jobOpening", {})
                row.update(posting_text=text(jo.get("description")), posted_at=(jo.get("datePosted") or "")[:10], comp_posted=jo.get("compensation") or "")
            except Exception: pass
        yield row

def workday(co):
    host, tenant, site = co["slug"].split("|")
    api = "https://%s/wday/cxs/%s/%s" % (host, tenant, site); offset = 0; total = None
    while True:
        d = json.loads(_req(api + "/jobs", {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": ""}))
        posts = d.get("jobPostings", [])
        for j in posts:
            title = (j.get("title") or "").strip()
            row = {"source_id": "wd:%s:%s" % (co["slug"], j.get("externalPath")), "role": title, "location": j.get("locationsText") or "",
                   "posting_url": "https://%s/en-US/%s%s" % (host, site, j.get("externalPath")), "posting_text": "", "comp_posted": "", "posted_at": ""}
            if SS.title_ok(title):
                try:
                    ji = json.loads(_req(api + j["externalPath"])).get("jobPostingInfo", {})
                    row.update(posting_text=text(ji.get("jobDescription")), posted_at=(ji.get("startDate") or "")[:10],
                               location=ji.get("location") or row["location"])
                except Exception: pass
            yield row
        if total is None: total = d.get("total") or 0     # Workday only reports the total on the first page
        offset += 20
        if not posts or offset >= min(total, 400): break

def ultipro(co):
    tenant, board = co["slug"].split("|")
    base = "https://recruiting.ultipro.ca/%s/JobBoard/%s" % (tenant, board)
    d = json.loads(_req(base + "/JobBoardView/LoadSearchResults", {"opportunitySearch": {"Top": 100, "Skip": 0, "QueryString": "", "OrderBy": [{"Value": "postedDateDesc", "PropertyName": "PostedDate", "Ascending": False}], "Filters": []},
        "matchCriteria": {"PreferredJobs": [], "Educations": [], "LicenseAndCertifications": [], "Skills": [], "hasNoLicenses": False, "SkippedSkills": []}}))
    for j in d.get("opportunities", []):
        title = (j.get("Title") or "").strip()
        locs = []
        for L in j.get("Locations") or []:
            a = L.get("Address") or {}
            locs.append(", ".join(filter(None, [L.get("LocalizedDescription") or "", a.get("City") or "", (a.get("State") or {}).get("Name") or "", (a.get("Country") or {}).get("Name") or ""])))
        url = "%s/OpportunityDetail?opportunityId=%s" % (base, j["Id"])
        row = {"source_id": "up:%s:%s" % (tenant, j["Id"]), "role": title, "location": "; ".join(locs), "posting_url": url, "posting_text": "", "comp_posted": "", "posted_at": (j.get("PostedDate") or "")[:10]}
        if SS.title_ok(title):
            try:
                h = _req(url, accept="text/html")
                m = re.search(r"CandidateOpportunityDetail\((\{.*?\})\)", h, re.S)
                if m: row["posting_text"] = text(json.loads(m.group(1)).get("Description"))
            except Exception: pass
        yield row

FETCH = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby, "bamboohr": bamboohr, "workday": workday, "ultipro": ultipro}

def known():
    db = os.path.join(ROOT, "gethired.db")
    if not os.path.exists(db): return set(), set()
    c = sqlite3.connect(db)
    try:
        ids = {r[0] for r in c.execute("SELECT source_id FROM applications WHERE source_id IS NOT NULL")}
        urls = {r[0] for r in c.execute("SELECT posting_url FROM applications WHERE posting_url IS NOT NULL")}
    except sqlite3.OperationalError: ids, urls = set(), set()   # CRM not opened yet: no applications table
    sp = os.path.join(HERE, "seen.json")                      # jobs your AI already judged and dropped
    if os.path.exists(sp): ids |= set(json.load(open(sp)).get("dropped", {}))
    return ids, urls

def keep(j):
    """Title matches your search, the posting doesn't mention an excluded phrase, and the job is in your area.
    Work setup (remote/hybrid/on-site) and fit are judged by your AI afterwards."""
    if not SS.title_ok(j["role"]): return False
    if SS.excluded(j.get("posting_text")): return False
    if SS.in_area(j.get("location"), j.get("posting_text")) or SS.in_area(j["role"]): return True
    loc = j.get("location") or ""
    if not loc.strip(): j["needs_location_check"] = True; return True   # no location given: Your AI checks
    return False

# ---------- TheirStack (paid credits: strictly capped) ----------
def theirstack(cfg_companies, log):
    setf, usef = (os.path.join(HERE, f) for f in ("theirstack.json", "theirstack_usage.json"))
    # Accounts in order: the backup account (theirstack2.key) is used only once the first is at its monthly cap.
    accounts = [(os.path.join(HERE, "theirstack.key"), ""), (os.path.join(HERE, "theirstack2.key"), "#2")]
    if not os.path.exists(setf): return []
    st = json.load(open(setf)); usage = json.load(open(usef)) if os.path.exists(usef) else {}
    import datetime as dt; month = dt.date.today().strftime("%Y-%m")
    keyf = None
    for kf, tag in accounts:
        if not os.path.exists(kf): continue
        used = usage.get(month + tag, 0)
        limit = min(st["daily_cap"], st["monthly_cap"] - used, 25)
        if limit > 0: keyf, ukey = kf, month + tag; break
        log.append("TheirStack%s: monthly cap reached (%d/%d credits)" % (tag, used, st["monthly_cap"]))
    if not keyf:
        log.append("TheirStack: all accounts at their monthly cap, skipped"); return []
    body = {"job_country_code_or": [SS.COUNTRY] if SS.COUNTRY else [], "discovered_at_max_age_days": 1, "posted_at_max_age_days": MAX_AGE_DAYS, "property_exists_or": ["final_url"], "company_type": "direct_employer",
            "job_title_or": SS.S.get("titles", []), "job_title_not": SS.S.get("titles_exclude", []),
            "job_description_contains_not": SS.S.get("exclude_if_posting_mentions", []),
            "company_name_not": sorted(set(st.get("exclude_companies", []) + [c["name"] for c in cfg_companies])),
            "limit": limit, "page": 0}
    req = urllib.request.Request("https://api.theirstack.com/v1/jobs/search", data=json.dumps(body).encode(),
        headers=dict(UA, **{"Authorization": "Bearer " + open(keyf).read().strip(), "Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=90) as r: data = json.loads(r.read().decode("utf-8")).get("data", [])
    usage[ukey] = used + len(data); json.dump(usage, open(usef, "w"))
    apiusage.log_call("theirstack", len(data), len(data), "backup" if ukey.endswith("#2") else "main")
    log.append("TheirStack (%s): %d jobs returned, %d credits used this month (cap %d)" % ("backup account" if ukey.endswith("#2") else "main account", len(data), usage[ukey], st["monthly_cap"]))
    out = []
    AGG = re.compile(r"linkedin\.com|indeed\.|glassdoor\.|ziprecruiter\.|jooble\.|talent\.com|jobgether\.|simplyhired\.", re.I)
    for j in data:
        if not j.get("final_url") or AGG.search(j["final_url"]):   # only jobs with the company's own apply page
            log.append("TheirStack: dropped (no company apply page): %s | %s" % (j.get("company"), j.get("job_title"))); continue
        where = ", ".join(filter(None, [", ".join(j.get("cities") or []), j.get("state_code"), SS.COUNTRY_NAME]))
        mode = "Remote" if j.get("remote") else ("Hybrid" if j.get("hybrid") else "")
        out.append({"source_id": "ts:%s" % j["id"], "role": (j.get("job_title") or "").strip(), "company": j.get("company") or "",
                    "location": where + (" (%s)" % mode if mode else ""), "work_mode": mode,
                    "posting_url": j.get("final_url"),
                    "posting_text": j.get("description") or "", "updated": j.get("date_posted"), "posted_at": (j.get("date_posted") or "")[:10],
                    "comp_posted": j.get("salary_string") or "", "ats": "theirstack", "source": "TheirStack"})
    return out

def fantastic(cfg_companies, log):
    """Fantastic.jobs active-ats trial. 1 request/day, capped by fantastic.json; skips quietly once the trial ends."""
    keyf, setf, usef = (os.path.join(HERE, f) for f in ("fantastic.key", "fantastic.json", "fantastic_usage.json"))
    if not (os.path.exists(keyf) and os.path.exists(setf)): return []
    st = json.load(open(setf)); usage = json.load(open(usef)) if os.path.exists(usef) else {"jobs": 0, "requests": 0}
    import datetime as dt
    if dt.date.today().isoformat() > st.get("trial_ends", "9999"): log.append("Fantastic.jobs: trial ended, skipped"); return []
    limit = min(st["per_run_limit"], st["total_job_cap"] - usage["jobs"])
    if limit <= 0 or usage["requests"] >= st["total_request_cap"]:
        log.append("Fantastic.jobs: trial cap reached (%d jobs, %d requests), skipped" % (usage["jobs"], usage["requests"])); return []
    names = sorted(set(st.get("exclude_companies", []) + [c["name"] for c in cfg_companies]))
    params = {"time_frame": st.get("time_frame", "24h"), "limit": limit, "location": SS.COUNTRY_NAME, "title": " OR ".join('"%s"' % t for t in SS.S.get("titles", [])), "description_format": "text",
              "organization_agency": "exclude", "exclude_organization": ",".join('"%s"' % n if "," in n else n for n in names)}
    if SS.SETUP == {"remote"}: params["ai_work_arrangement"] = "Remote Solely,Remote OK"   # remote-only search
    req = urllib.request.Request("https://data.fantastic.jobs/v1/active-ats?" + urllib.parse.urlencode(params),
                                 headers=dict(UA, **{"Authorization": "Bearer " + open(keyf).read().strip()}))
    usage["requests"] += 1
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            data = json.loads(r.read().decode("utf-8"))
            left = r.headers.get("x-api-jobs-remaining")
    except urllib.error.HTTPError as e:
        json.dump(usage, open(usef, "w"))
        apiusage.log_call("fantastic", 0, 0, note="HTTP %d" % e.code)
        if e.code == 403: log.append("Fantastic.jobs: 403 (trial used up or expired), skipped"); return []
        raise
    data = data if isinstance(data, list) else data.get("data", [])
    usage["jobs"] += len(data)
    if left is not None: usage["server_jobs_left"] = int(left)
    json.dump(usage, open(usef, "w"))
    apiusage.log_call("fantastic", len(data), len(data), note="1 request")
    log.append("Fantastic.jobs: %d jobs returned; trial use %d/%d jobs, %d/%d requests (server says %s jobs left)" % (
        len(data), usage["jobs"], st["total_job_cap"], usage["requests"], st["total_request_cap"], left))
    tn = SS.TITLES_OUT or re.compile(r"$^")
    out = []
    for j in data:
        if tn.search(j.get("title") or ""): continue
        locs = j.get("locations_normalized") or []
        where = "; ".join(l if isinstance(l, str) else ", ".join(filter(None, [l.get("city"), l.get("region"), l.get("country")])) for l in locs) or SS.COUNTRY_NAME
        mode = j.get("ai_work_arrangement") or ""
        out.append({"source_id": "fj:%s" % j.get("id"), "role": (j.get("title") or "").strip(), "company": j.get("organization") or "",
                    "location": where + (" (%s)" % mode if mode else ""), "work_mode": mode,
                    "posting_url": j.get("url"), "posting_text": j.get("description_text") or "",
                    "posted_at": (j.get("date_posted") or "")[:10],
                    "comp_posted": ("%s-%s %s" % (j.get("ai_salary_min_value"), j.get("ai_salary_max_value"), j.get("ai_salary_unit_text") or "")) if j.get("ai_salary_min_value") else "",
                    "ats": j.get("source") or "fantastic", "source": "Fantastic.jobs (%s)" % (j.get("source") or "ATS")})
    return out

def jsearch(log):
    """JSearch (Google for Jobs data). Capped by jsearch.json monthly_cap; 1 request per query."""
    keyf, setf, usef = (os.path.join(HERE, f) for f in ("jsearch.key", "jsearch.json", "jsearch_usage.json"))
    if not (os.path.exists(keyf) and os.path.exists(setf)): return []
    st = json.load(open(setf)); usage = json.load(open(usef)) if os.path.exists(usef) else {}
    import datetime as dt; month = dt.date.today().strftime("%Y-%m"); used = usage.get(month, 0)
    excl = {c.lower() for c in st.get("exclude_companies", [])}
    out, key = [], open(keyf).read().strip()
    # Queries: the ones in jsearch.json, or one per search title (remote-only if your work setup is remote only)
    queries = st.get("queries") or [{"query": t, "work_from_home": SS.SETUP == {"remote"}} for t in SS.S.get("titles", [])[:3]]
    for q in queries:
        if used >= st["monthly_cap"]:
            log.append("JSearch: monthly cap reached (%d/%d requests), stopped" % (used, st["monthly_cap"])); break
        params = {"query": q["query"] + (" in " + q["location_hint"] if q.get("location_hint") else ""), "country": SS.COUNTRY.lower(),
                  "date_posted": st.get("date_posted", "3days"), "work_from_home": "true" if q.get("work_from_home") else "false"}
        req = urllib.request.Request("https://api.openwebninja.com/jsearch/search-v2?" + urllib.parse.urlencode(params),
                                     headers=dict(UA, **{"x-api-key": key}))
        used += 1; usage[month] = used; json.dump(usage, open(usef, "w"))
        with urllib.request.urlopen(req, timeout=60) as r: data = json.loads(r.read().decode("utf-8")).get("data") or {}
        jobs = data.get("jobs", []) if isinstance(data, dict) else data
        apiusage.log_call("jsearch", 1, len(jobs), note=q["query"])
        for j in jobs:
            co = (j.get("employer_name") or "").strip()
            if co.lower() in excl: continue
            mode = "Remote" if (j.get("job_is_remote") or q.get("work_from_home")) else (j.get("work_arrangement") or "").title()
            via = j.get("job_publisher") or "job board"
            out.append({"source_id": "js:%s" % j.get("job_id"), "role": (j.get("job_title") or "").strip(), "company": co,
                        "location": (j.get("job_location") or SS.COUNTRY_NAME) + (" (%s)" % mode if mode else ""), "work_mode": mode,
                        "posting_url": j.get("job_apply_link") or j.get("job_google_link"),
                        "posting_text": j.get("job_description") or "", "posted_at": (j.get("job_posted_at_datetime_utc") or "")[:10],
                        "comp_posted": j.get("job_salary_string") or "", "ats": "jsearch", "source": "JSearch (via %s)" % via,
                        "flags": "Board listing via %s: confirm on company careers page" % via})
    log.append("JSearch: %d jobs returned, %d of %d requests used this month" % (len(out), used, st["monthly_cap"]))
    return out


def too_old(j):
    import datetime as dt
    if not j.get("posted_at"): j["posted_unknown"] = True; return False      # keep, but flag for your AI
    try: return (dt.date.today() - dt.date.fromisoformat(j["posted_at"][:10])).days > MAX_AGE_DAYS
    except ValueError: return False

def board_ids(cfg):
    """source_ids of every job currently listed on each company board (a listed job is an open job)."""
    live, failed = {}, []
    for co in cfg["companies"]:
        try:
            for j in FETCH[co["ats"]](co): live[j["source_id"]] = j.get("posted_at", "")
        except Exception as e: failed.append(co["ats"] + ":" + co["slug"])
    return live, failed

def check_active():
    """Re-check every open CRM job against its live board. Prints JSON: still_open / closed / cant_check."""
    cfg = json.load(open(os.path.join(HERE, "companies.json")))
    c = sqlite3.connect(os.path.join(ROOT, "gethired.db"))
    open_jobs = c.execute("SELECT id, company, role, source_id, posting_url FROM applications WHERE status IN ('To Review','Approved','Manual','Target')").fetchall()
    extra = []
    for _, _, _, sid0, url0 in open_jobs:
        for pat, ats in ((r"greenhouse\.io/([\w-]+)/jobs/\d+", "greenhouse"), (r"jobs\.ashbyhq\.com/([\w.-]+)/", "ashby"), (r"jobs\.lever\.co/([\w.-]+)/", "lever")):
            m = re.search(pat, url0 or "")
            if m and not any(c["ats"] == ats and c["slug"] == m.group(1) for c in cfg["companies"] + extra):
                extra.append({"name": m.group(1), "ats": ats, "slug": m.group(1)})
    live, failed = board_ids({"companies": cfg["companies"] + extra})
    res = {"still_open": [], "closed": [], "cant_check": []}
    for aid, co, role, sid, url in open_jobs:
        if (not sid or sid.startswith("ts:")) and url:   # hand-added or TheirStack jobs: work out the board id from the link
            sid = None
            m = re.search(r"greenhouse\.io/(?:embed/job_app\?for=)?([\w-]+)/jobs/(\d+)", url) 
            if m: sid = "gh:%s:%s" % (m.group(1), m.group(2))
            m = re.search(r"jobs\.ashbyhq\.com/([\w.-]+)/([0-9a-f-]{36})", url)
            if m: sid = "ab:%s:%s" % (m.group(1), m.group(2))
            m = re.search(r"jobs\.lever\.co/([\w.-]+)/([0-9a-f-]{36})", url)
            if m: sid = "lv:%s:%s" % (m.group(1), m.group(2))
        prefix = (sid or "").split(":")[0]
        board = ":".join((sid or "").split(":")[:2]);  board = {"gh": "greenhouse", "lv": "lever", "ab": "ashby", "bh": "bamboohr", "wd": "workday", "up": "ultipro"}.get(board.split(":")[0], "?") + ":" + board.split(":")[1] if ":" in board else board
        if prefix in ("gh", "lv", "ab", "bh", "wd", "up") and board not in failed:
            if sid in live: res["still_open"].append({"id": aid, "job": "%s | %s" % (co, role), "posted_at": live[sid]})
            else: res["closed"].append({"id": aid, "job": "%s | %s" % (co, role)})
        else:
            res["cant_check"].append({"id": aid, "job": "%s | %s" % (co, role), "url": url})
    print(json.dumps(res, indent=1))

# ---- duplicate check across sources: same company (with known aliases) and the same or nearly the same title ----
CO_ALIASES = {}   # company renames to treat as the same company, e.g. {"old name": "new name"}
def _co(x):
    x = re.sub(r"\(.*?\)", " ", (x or "").lower()); x = re.sub(r"[^a-z0-9 ]", " ", x)
    x = re.sub(r"\b(inc|ltd|llc|corp|corporation|co|limited|careers|ulc|lp|the)\b", " ", x); x = " ".join(x.split())
    return CO_ALIASES.get(x, x)
def _role(x): return " ".join(re.sub(r"[^a-z0-9 ]", " ", (x or "").lower()).split())
def known_pairs():
    """(company, title) for every job already in the CRM or already reviewed/dropped in seen.json."""
    pairs = set()
    try:
        con = sqlite3.connect(os.path.join(ROOT, "gethired.db"))
        pairs |= {(_co(c), _role(r)) for c, r in con.execute("SELECT company, role FROM applications")}
    except Exception: pass
    sp = os.path.join(HERE, "seen.json")
    if os.path.exists(sp):
        for v in json.load(open(sp)).get("dropped", {}).values():
            v = v.split(": ", 1)[-1]
            if " | " in v: c, r = v.split(" | ", 1); pairs.add((_co(c), _role(r)))
    return pairs
def is_dup(j, pairs):
    import difflib
    c, r = _co(j.get("company")), _role(j.get("role"))
    for pc, pr in pairs:
        if pc == c and (pr == r or difflib.SequenceMatcher(None, pr, r).ratio() >= 0.9): return True
    return False

def usage_report():
    print("API usage left:")
    for r in apiusage.summary():
        print("  %-20s %d of %d %s used %s, %d left (%s)" % (r["api"], r["used"], r["cap"], r["unit"], r["period"], r["left"], r["note"]))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=os.path.join(HERE, "candidates.json"))
    ap.add_argument("--check-active", action="store_true", help="re-check open CRM jobs are still on their boards")
    ap.add_argument("--no-theirstack", action="store_true", help="skip TheirStack (no credits spent)")
    ap.add_argument("--no-jsearch", action="store_true", help="skip JSearch (no requests spent)")
    ap.add_argument("--no-fantastic", action="store_true", help="skip Fantastic.jobs (no trial credits spent)")
    ap.add_argument("--only", choices=["boards", "theirstack", "jsearch", "fantastic"], help="run one source on its own")
    ap.add_argument("--usage", action="store_true", help="print API usage left and exit (spends nothing)")
    a = ap.parse_args()
    if a.check_active: return check_active() or 0
    if a.usage: return usage_report() or 0
    if a.only:   # run a single source: switch every other source off
        a.no_theirstack, a.no_jsearch, a.no_fantastic = a.only != "theirstack", a.only != "jsearch", a.only != "fantastic"
    if not SS.ready(): print(SS.NOT_READY); return 1
    cfg = json.load(open(os.path.join(HERE, "companies.json")))
    ids, urls = known(); out, errors, scanned, old = [], [], 0, 0
    for co in ([] if a.only and a.only != "boards" else cfg["companies"]):
        try:
            for j in FETCH[co["ats"]](co):
                scanned += 1
                if j["source_id"] in ids or j["posting_url"] in urls or not keep(j): continue
                if too_old(j): old += 1; continue
                j.update({"company": co["name"], "ats": co["ats"], "source": "%s board" % co["ats"].title()})
                out.append(j)
        except Exception as e:
            errors.append("%s (%s/%s): %s" % (co["name"], co["ats"], co["slug"], e))
    log = []
    try:
        per_co = {}
        # Fantastic.jobs runs first until its trial ends , so when the same job comes back
        # from several sources the Fantastic.jobs copy (direct company-site link) is the one kept.
        paid = []
        try: paid += [] if a.no_fantastic else fantastic(cfg["companies"], log)
        except Exception as e: errors.append("Fantastic.jobs: %s" % e)
        paid += [] if a.no_theirstack else theirstack(cfg["companies"], log)
        try: paid += [] if a.no_jsearch else jsearch(log)
        except Exception as e: errors.append("JSearch: %s" % e)
        # board listings get new IDs each time, so also skip any company + title already reviewed or dropped
        norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
        sd = json.load(open(os.path.join(HERE, "seen.json"))).get("dropped", {}) if os.path.exists(os.path.join(HERE, "seen.json")) else {}
        reviewed = {norm(v.split(": ", 1)[-1]) for v in sd.values() if " | " in v}
        try:
            con = sqlite3.connect(os.path.join(ROOT, "gethired.db"))
            reviewed |= {norm("%s | %s" % r) for r in con.execute("SELECT company, role FROM applications")}
        except sqlite3.OperationalError: pass   # no CRM database yet (first run)
        paid = [j for j in paid if norm("%s | %s" % (j["company"], j["role"])) not in reviewed]
        for j in paid:
            key = (j["company"].lower(), re.sub(r"\(.*?\)|[^a-z ]", "", j["role"].lower()).strip())
            if j["source_id"] in ids or j["posting_url"] in urls or key in per_co or not keep(j): continue
            if too_old(j): old += 1; continue
            per_co[key] = 1; out.append(j)          # one per company+title: drops multi-city spam
    except Exception as e:
        errors.append("TheirStack: %s" % e)
    pairs = known_pairs(); before = len(out)
    out = [j for j in out if not is_dup(j, pairs)]
    if before != len(out): print("Skipped %d duplicate(s) of jobs already in the CRM or already reviewed" % (before - len(out)))
    json.dump(out, open(a.out, "w"), indent=1)
    for l in log: print(l)
    print("Scanned %d postings across %d boards -> %d new candidates (skipped %d posted more than %d days ago) -> %s" % (scanned, len(cfg["companies"]), len(out), old, MAX_AGE_DAYS, os.path.relpath(a.out, ROOT)))
    for e in errors: print("BOARD FAILED: " + e)
    usage_report()
    return 0 if not errors or out else 1

if __name__ == "__main__":
    sys.exit(main())
