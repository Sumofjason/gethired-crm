#!/usr/bin/env python3
"""Gethired CRM - job search tracker. Data lives in gethired.db (SQLite).
Run `python3 crm.py -h` for commands. Every write regenerates dashboard.html."""
import argparse, csv, datetime as dt, json, os, re, shutil, sqlite3, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(ROOT, "gethired.db")
APPS_DIR = os.path.join(ROOT, "applications")

STATUSES = ["To Review", "Approved", "Manual", "Target", "Applied", "Screening", "Interviewing", "Final Round",
            "Offer", "Accepted", "Rejected", "Withdrawn", "Ghosted", "Skipped"]
CLOSED = {"Accepted", "Rejected", "Withdrawn", "Ghosted", "Skipped"}
AUTO_FU = "Follow up (no reply yet)"   # email follow-up, set only when the confirmation came from an address a person can reply to
NOREPLY_RE = re.compile(r"no-?reply|do-?not-?reply|donotreply|mailer-daemon", re.I)
EXTRA_COLS = ["skip_reason", "prep_file", "user_notes", "fit_summary", "flags", "source_id", "ats", "discovered_at", "manual_reason", "excitement", "posted_at", "verified_at", "apply_email", "mail_confirmed", "mail_confirmed_at", "mail_reply", "mail_reply_at", "mail_thread", "mail_sender", "mail_noreply", "team_connected", "team_connected_at"]
ACTIVITY_TYPES = ["applied", "outreach", "email", "call", "screen", "interview",
                  "assessment", "follow-up", "thank-you", "reference", "offer",
                  "rejection", "status", "note"]
APP_FIELDS = ["company", "role", "posting_url", "source", "location", "work_mode",
              "comp_posted", "status", "fit", "date_applied", "referral",
              "resume_file", "resume_version", "cover_letter_file",
              "cover_letter_version", "posting_file", "user_notes", "fit_summary", "flags", "source_id", "ats", "discovered_at", "manual_reason", "excitement", "posted_at", "verified_at", "next_action",
              "next_action_date", "offer_details", "rejection_reason", "notes", "apply_email", "mail_confirmed", "mail_confirmed_at", "mail_reply", "mail_reply_at", "mail_thread", "prep_file", "skip_reason", "mail_sender", "mail_noreply", "team_connected", "team_connected_at"]
CONTACT_FIELDS = ["name", "title", "company", "email", "phone", "linkedin",
                  "relationship", "application_id", "last_contacted", "notes"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  company TEXT NOT NULL, role TEXT NOT NULL,
  posting_url TEXT, source TEXT, location TEXT, work_mode TEXT,
  comp_posted TEXT, status TEXT NOT NULL DEFAULT 'Target', fit TEXT,
  date_applied TEXT, referral TEXT,
  resume_file TEXT, resume_version TEXT,
  cover_letter_file TEXT, cover_letter_version TEXT, posting_file TEXT,
  next_action TEXT, next_action_date TEXT,
  offer_details TEXT, rejection_reason TEXT, notes TEXT,
  folder TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS contacts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL, title TEXT, company TEXT, email TEXT, phone TEXT,
  linkedin TEXT, relationship TEXT,
  application_id INTEGER REFERENCES applications(id),
  last_contacted TEXT, notes TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS activities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_id INTEGER REFERENCES applications(id),
  contact_id INTEGER REFERENCES contacts(id),
  date TEXT NOT NULL, type TEXT NOT NULL, summary TEXT, outcome TEXT,
  created_at TEXT);
CREATE TABLE IF NOT EXISTS companies (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE, category TEXT, source TEXT, ats TEXT, slug TEXT,
  careers_url TEXT, gen_title TEXT, gen_url TEXT, open_roles INTEGER, roles TEXT,
  strengths TEXT, fit TEXT, culture TEXT, status TEXT, check_method TEXT,
  user_notes TEXT, last_checked TEXT, created_at TEXT, updated_at TEXT);
"""

def now(): return dt.datetime.now().isoformat(timespec="seconds")
def today(): return dt.date.today().isoformat()
def load_me():
    """Your details (config.json; falls back to config.example.json). Used for the cover-letter header and connection notes."""
    for f in ("config.json", "config.example.json"):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            try: return json.load(open(p))
            except Exception: pass
    return {}
def resume_file():
    """Your base resume, as set in config.json ("resume_file")."""
    return load_me().get("resume_file") or "library/resumes/resume.pdf"
def slug(s): return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:40]

def conn():
    # journal_mode=MEMORY: no -journal file on disk, so saves never need to delete files
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=MEMORY")
    c.executescript(SCHEMA)
    have = {r[1] for r in c.execute("PRAGMA table_info(applications)")}
    for col in EXTRA_COLS:
        if col not in have: c.execute("ALTER TABLE applications ADD COLUMN %s TEXT" % col)
    have_co = {r[1] for r in c.execute("PRAGMA table_info(companies)")}
    for col in ("rating", "remote_share", "claude_rec", "claude_why"):   # rating = the user's 1-5 stars; the rest from feed/recon_refresh.py
        if col not in have_co: c.execute("ALTER TABLE companies ADD COLUMN %s TEXT" % col)
    return c

def backup():
    if os.path.exists(DB): shutil.copyfile(DB, os.path.join(ROOT, "gethired.backup.db"))

def rows(c, sql, *a): return [dict(r) for r in c.execute(sql, a).fetchall()]

def norm_status(s):
    for st in STATUSES:
        if st.lower() == (s or "").lower(): return st
    sys.exit("Unknown status '%s'. Use one of: %s" % (s, ", ".join(STATUSES)))

def parse_kv(pairs, allowed):
    out = {}
    for p in pairs:
        if "=" not in p: sys.exit("Expected key=value, got '%s'" % p)
        k, v = p.split("=", 1); k = k.strip()
        if k not in allowed: sys.exit("Unknown field '%s'. Allowed: %s" % (k, ", ".join(allowed)))
        out[k] = v
    return out

def get_app(c, aid):
    r = c.execute("SELECT * FROM applications WHERE id=?", (aid,)).fetchone()
    if not r: sys.exit("No application #%s" % aid)
    return dict(r)

def log_activity(c, aid, typ, summary, date=None, contact=None, outcome=None):
    c.execute("INSERT INTO activities(application_id,contact_id,date,type,summary,outcome,created_at) VALUES(?,?,?,?,?,?,?)",
              (aid, contact, date or today(), typ, summary, outcome, now()))

def apply_app_update(c, aid, fields):
    app = get_app(c, aid)
    if "status" in fields:
        fields["status"] = norm_status(fields["status"])
        if fields["status"] != app["status"]:
            log_activity(c, aid, "status", "%s -> %s" % (app["status"], fields["status"]))
            if fields["status"] == "Applied" and not app["date_applied"] and "date_applied" not in fields:
                fields["date_applied"] = today()
            # no automatic follow-up on Applied any more: it comes from the confirmation email (see cmd_mail)
            # leaving the pipeline clears the automatic follow-up
            if fields["status"] in CLOSED and app["next_action"] == AUTO_FU and "next_action" not in fields:
                fields["next_action"] = ""; fields["next_action_date"] = ""
    if fields.get("mail_reply") == "1" and app["next_action"] == AUTO_FU and "next_action" not in fields:
        fields["next_action"] = ""; fields["next_action_date"] = ""   # they replied: no need to chase
    if not fields: return
    fields["updated_at"] = now()
    c.execute("UPDATE applications SET %s WHERE id=?" % ", ".join(k + "=?" for k in fields),
              list(fields.values()) + [aid])

# ---------- commands ----------
def cmd_add(a):
    c = conn()
    f = parse_kv(a.fields, APP_FIELDS)
    f["company"], f["role"] = a.company, a.role
    f["status"] = norm_status(f.get("status", "Target"))
    if f["status"] != "Target" and not f.get("date_applied"): f["date_applied"] = today()
    f["created_at"] = f["updated_at"] = now()
    cur = c.execute("INSERT INTO applications(%s) VALUES(%s)" % (",".join(f), ",".join("?" * len(f))), list(f.values()))
    aid = cur.lastrowid
    folder = "applications/%03d_%s_%s" % (aid, slug(a.company), slug(a.role))
    os.makedirs(os.path.join(ROOT, folder), exist_ok=True)
    c.execute("UPDATE applications SET folder=? WHERE id=?", (folder, aid))
    log_activity(c, aid, "applied" if f["status"] == "Applied" else "note",
                 "Created with status %s" % f["status"], date=f.get("date_applied"))
    c.commit(); build_dashboard(c)
    print("Added application #%d: %s - %s  [%s]\nFolder: %s" % (aid, a.company, a.role, f["status"], folder))

def cmd_mail(a):
    """Record an email from the job-search inbox: confirmation (application received) or reply (a person/company responded)."""
    c = conn(); app = get_app(c, a.id); d = a.date or today(); f = {}
    if a.kind == "confirmation":
        f.update(mail_confirmed="1", mail_confirmed_at=d)
        if app["status"] in ("To Review", "Approved", "Manual", "Target"):
            f["status"] = "Applied"
            if not app["date_applied"]: f["date_applied"] = d
            if not app["resume_file"]: f["resume_file"] = resume_file()
        # Email follow-up only when a person can answer the confirmation's sender.
        # --replyable yes|no is your AI's call after reading the email; without it, guess from the address.
        if a.sender: f["mail_sender"] = a.sender
        rep = a.replyable or ("no" if a.sender and NOREPLY_RE.search(a.sender) else "")
        if rep: f["mail_noreply"] = "1" if rep == "no" else "0"
        if rep == "no" and app["next_action"] == AUTO_FU:
            f["next_action"] = ""; f["next_action_date"] = ""
        if rep == "yes" and not app["next_action_date"] and app["mail_reply"] != "1":
            base = f.get("date_applied") or app["date_applied"] or d
            f["next_action"] = AUTO_FU
            f["next_action_date"] = (dt.date.fromisoformat(base[:10]) + dt.timedelta(days=7)).isoformat()
    else:
        f.update(mail_reply="1", mail_reply_at=d)
    if a.thread: f["mail_thread"] = a.thread
    if not app["apply_email"]: f["apply_email"] = "jobsearch"
    apply_app_update(c, a.id, f)
    log_activity(c, a.id, "email", a.summary or ("Application confirmation received" if a.kind == "confirmation" else "Reply received"), d)
    c.commit(); build_dashboard(c)
    print("#%d %s: %s recorded%s" % (a.id, app["company"], a.kind, " (status -> Applied)" if f.get("status") else ""))

def cmd_set(a):
    c = conn(); f = parse_kv(a.fields, APP_FIELDS)
    apply_app_update(c, a.id, f); c.commit(); build_dashboard(c)
    print("Updated #%d: %s" % (a.id, ", ".join("%s=%s" % kv for kv in f.items() if kv[0] != "updated_at")))

def cmd_attach(a):
    c = conn(); app = get_app(c, a.id)
    if not os.path.isfile(a.path): sys.exit("File not found: %s" % a.path)
    kind = a.kind
    base = {"resume": "Resume", "cover": "CoverLetter", "posting": "JobPosting", "other": None}[kind]
    ext = os.path.splitext(a.path)[1]
    name = os.path.basename(a.path) if base is None else "%s_%s%s" % (base, slug(app["company"]), ext)
    dest_rel = os.path.join(app["folder"], name)
    shutil.copy2(a.path, os.path.join(ROOT, dest_rel))
    f = {}
    if kind == "resume":
        f["resume_file"] = dest_rel
        if a.version: f["resume_version"] = a.version
    elif kind == "cover":
        f["cover_letter_file"] = dest_rel
        if a.version: f["cover_letter_version"] = a.version
    elif kind == "posting":
        f["posting_file"] = dest_rel
    if f: apply_app_update(c, a.id, f)
    log_activity(c, a.id, "note", "Attached %s: %s%s" % (kind, name, " (%s)" % a.version if a.version else ""))
    c.commit(); build_dashboard(c); print("Saved %s -> %s" % (kind, dest_rel))

def cmd_log(a):
    c = conn(); get_app(c, a.id)
    if a.type not in ACTIVITY_TYPES: sys.exit("Unknown type. Use: " + ", ".join(ACTIVITY_TYPES))
    log_activity(c, a.id, a.type, a.summary, a.date, a.contact, a.outcome)
    if a.contact:
        c.execute("UPDATE contacts SET last_contacted=?, updated_at=? WHERE id=?", (a.date or today(), now(), a.contact))
    c.execute("UPDATE applications SET updated_at=? WHERE id=?", (now(), a.id))
    c.commit(); build_dashboard(c); print("Logged %s on #%d" % (a.type, a.id))

def cmd_contact(a):
    c = conn()
    if a.action == "add":
        f = parse_kv(a.fields, CONTACT_FIELDS)
        if "name" not in f: sys.exit("contact add needs name=...")
        f["created_at"] = f["updated_at"] = now()
        cur = c.execute("INSERT INTO contacts(%s) VALUES(%s)" % (",".join(f), ",".join("?" * len(f))), list(f.values()))
        print("Added contact #%d: %s" % (cur.lastrowid, f["name"]))
    elif a.action == "set":
        if not a.fields: sys.exit("contact set ID key=value ...")
        cid, f = int(a.fields[0]), parse_kv(a.fields[1:], CONTACT_FIELDS)
        f["updated_at"] = now()
        c.execute("UPDATE contacts SET %s WHERE id=?" % ", ".join(k + "=?" for k in f), list(f.values()) + [cid])
        print("Updated contact #%d" % cid)
    else:
        for r in rows(c, "SELECT * FROM contacts ORDER BY company, name"):
            print("#%-3d %-24s %-22s %-20s %s" % (r["id"], r["name"], (r["title"] or "")[:22], (r["company"] or "")[:20], r["email"] or r["linkedin"] or ""))
        return
    c.commit(); build_dashboard(c)

def cmd_list(a):
    c = conn(); q = "SELECT * FROM applications"; args = []
    if a.status: q += " WHERE status=?"; args.append(norm_status(a.status))
    q += " ORDER BY updated_at DESC"
    data = rows(c, q, *args)
    if a.open: data = [r for r in data if r["status"] not in CLOSED]
    if not data: print("No applications."); return
    for r in data:
        print("#%-3d %-13s %-20s %-30s applied:%-10s next:%s %s" % (r["id"], r["status"], r["company"][:20], r["role"][:30],
              r["date_applied"] or "-", r["next_action_date"] or "", r["next_action"] or ""))

def cmd_show(a):
    c = conn(); app = get_app(c, a.id)
    for k, v in app.items():
        if v not in (None, ""): print("%-20s %s" % (k, v))
    cs = rows(c, "SELECT * FROM contacts WHERE application_id=?", a.id)
    if cs:
        print("\nContacts:")
        for r in cs: print("  #%d %s - %s (%s) %s" % (r["id"], r["name"], r["title"] or "", r["relationship"] or "", r["email"] or ""))
    print("\nTimeline:")
    for r in rows(c, "SELECT * FROM activities WHERE application_id=? ORDER BY date, id", a.id):
        print("  %s  %-11s %s%s" % (r["date"], r["type"], r["summary"] or "", " -> " + r["outcome"] if r["outcome"] else ""))

def due_items(c, days=0):
    cutoff = (dt.date.today() + dt.timedelta(days=days)).isoformat()
    due = [r for r in rows(c, "SELECT * FROM applications WHERE next_action_date IS NOT NULL AND next_action_date<>'' AND next_action_date<=? ORDER BY next_action_date", cutoff)
           if r["status"] not in CLOSED]
    stale_cut = (dt.date.today() - dt.timedelta(days=14)).isoformat()
    stale = []
    for r in rows(c, "SELECT a.*, (SELECT MAX(date) FROM activities WHERE application_id=a.id) AS last_activity FROM applications a"):
        if r["status"] in CLOSED or r["status"] == "Target": continue
        if (r["last_activity"] or "") < stale_cut and not r["next_action_date"]: stale.append(r)
    return due, stale

def cmd_due(a):
    c = conn(); due, stale = due_items(c, a.days)
    print("Next actions due (through +%d days):" % a.days)
    for r in due: print("  %s  #%d %s - %s: %s" % (r["next_action_date"], r["id"], r["company"], r["role"], r["next_action"] or "(no action text)"))
    if not due: print("  none")
    print("\nNo activity in 14+ days and no next action set:")
    for r in stale: print("  #%d %s - %s [%s] last: %s" % (r["id"], r["company"], r["role"], r["status"], r["last_activity"]))
    if not stale: print("  none")

def cmd_export(a):
    c = conn(); os.makedirs(os.path.join(ROOT, "exports"), exist_ok=True)
    for t in ["applications", "contacts", "activities"]:
        data = rows(c, "SELECT * FROM %s" % t)
        p = os.path.join(ROOT, "exports", t + ".csv")
        with open(p, "w", newline="") as fh:
            cols = [d[1] for d in c.execute("PRAGMA table_info(%s)" % t)]
            w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(data)
        print("Wrote exports/%s.csv (%d rows)" % (t, len(data)))

COMPANY_STATUSES = ["Watching", "General application to send", "General application sent", "Careers page to find", "Not interested"]
RECON_FIELDS = ["category", "source", "ats", "slug", "careers_url", "gen_title", "gen_url", "open_roles", "roles", "strengths", "fit", "culture", "check_method", "last_checked"]
def cmd_recon_import(a):
    """Add or refresh Recon companies from a JSON list (matched by name). Keeps the user's status and notes."""
    c = conn(); items = json.load(open(a.path)); new = upd = 0
    for it in items:
        it = dict(it); it.setdefault("check_method", it.pop("check", None)); it["last_checked"] = it.get("last_checked") or today()
        row = c.execute("SELECT id, status FROM companies WHERE name=?", (it["name"],)).fetchone()
        f = {k: it.get(k) for k in RECON_FIELDS if k in it}
        if row:
            if row["status"] in ("General application sent", "Not interested"): pass
            elif it.get("status"): f["status"] = it["status"]
            f["updated_at"] = now()
            c.execute("UPDATE companies SET %s WHERE id=?" % ",".join(k + "=?" for k in f), list(f.values()) + [row["id"]]); upd += 1
        else:
            f.update(name=it["name"], status=it.get("status") or "Watching", created_at=now(), updated_at=now())
            c.execute("INSERT INTO companies(%s) VALUES(%s)" % (",".join(f), ",".join("?" * len(f))), list(f.values())); new += 1
    c.commit(); build_dashboard(c); print("Recon: %d new, %d refreshed" % (new, upd))

def cmd_dashboard(a):
    build_dashboard(conn()); print("dashboard.html regenerated")

# ---------- dashboard ----------
def api_usage():
    """Usage left on each job-search API (read from feed/*_usage.json by feed/apiusage.py)."""
    try:
        sys.path.insert(0, os.path.join(ROOT, "feed")); import apiusage
        return apiusage.summary()
    except Exception as e:
        return [{"api": "usage unavailable", "note": str(e)}]

def cmd_usage(a):
    for r in api_usage():
        if "cap" not in r: print(r["api"], r.get("note", "")); continue
        print("%-20s %4d of %4d %s used %s -> %4d left  (%s; last call %s)" % (r["api"], r["used"], r["cap"], r["unit"], r["period"], r["left"], r["note"], r.get("last_call") or "never"))

def build_dashboard(c):
    backup()
    due, stale = due_items(c, 3)
    data = {"me": load_me(), 
        "generated": now(), "statuses": STATUSES, "closed": sorted(CLOSED),
        "apps": rows(c, "SELECT * FROM applications ORDER BY updated_at DESC"),
        "contacts": rows(c, "SELECT * FROM contacts ORDER BY company, name"),
        "activities": rows(c, "SELECT * FROM activities ORDER BY date DESC, id DESC"),
        "companies": rows(c, "SELECT * FROM companies ORDER BY open_roles DESC, name"),
        "due": [r["id"] for r in due], "stale": [r["id"] for r in stale],
        "review_status": review_status(),
        "api_usage": api_usage(),
    }
    with open(os.path.join(ROOT, "dashboard_template.html"), encoding="utf-8") as fh: tpl = fh.read()
    html = tpl.replace("/*__DATA__*/null", json.dumps(data).replace("</", "<\\/"))
    with open(os.path.join(ROOT, "dashboard.html"), "w", encoding="utf-8") as fh: fh.write(html)
    return html

# ---------- daily pipeline: import + review server ----------
def cmd_import(a):
    """Import job candidates (JSON list) as 'To Review'. Skips anything already in the CRM."""
    c = conn(); items = json.load(open(a.path))
    seen_ids = {r["source_id"] for r in rows(c, "SELECT source_id FROM applications WHERE source_id IS NOT NULL")}
    seen_urls = {r["posting_url"] for r in rows(c, "SELECT posting_url FROM applications WHERE posting_url IS NOT NULL")}
    added = 0
    for it in items:
        if it.get("source_id") in seen_ids or it.get("posting_url") in seen_urls: continue
        f = {k: it.get(k) for k in ["company", "role", "posting_url", "location", "work_mode", "comp_posted",
                                     "fit", "fit_summary", "flags", "source_id", "ats", "source", "posted_at"] if it.get(k)}
        f["status"] = "To Review"; f["discovered_at"] = today(); f["created_at"] = f["updated_at"] = now()
        cur = c.execute("INSERT INTO applications(%s) VALUES(%s)" % (",".join(f), ",".join("?" * len(f))), list(f.values()))
        aid = cur.lastrowid
        folder = "applications/%03d_%s_%s" % (aid, slug(f["company"]), slug(f["role"]))
        os.makedirs(os.path.join(ROOT, folder), exist_ok=True)
        upd = {"folder": folder}
        if it.get("posting_text"):
            pf = os.path.join(folder, "JobPosting.md")
            with open(os.path.join(ROOT, pf), "w", encoding="utf-8") as fh:
                fh.write("# %s - %s\n\nSource: %s\nRetrieved: %s\n\n%s\n" % (f["company"], f["role"], f.get("posting_url", ""), today(), it["posting_text"]))
            upd["posting_file"] = pf
        c.execute("UPDATE applications SET %s WHERE id=?" % ", ".join(k + "=?" for k in upd), list(upd.values()) + [aid])
        log_activity(c, aid, "note", "Found by daily search (%s)" % (f.get("source") or f.get("ats") or "feed"))
        seen_ids.add(it.get("source_id")); seen_urls.add(it.get("posting_url")); added += 1
        print("#%d %s - %s" % (aid, f["company"], f["role"]))
    c.commit(); build_dashboard(c); print("Imported %d new (skipped %d already known)" % (added, len(items) - added))

REVIEW_STATUS = os.path.join(ROOT, "review_status.json")
def review_status():
    try: return json.load(open(REVIEW_STATUS))
    except Exception: return {"reviewed_at": None, "last_apply_at": None}
def save_review_status(st):
    with open(REVIEW_STATUS, "w") as fh: json.dump(st, fh, indent=1)

def cmd_review_status(a):
    st = review_status()
    if a.mark_applied:
        st["last_apply_at"] = now(); st["reviewed_at"] = None; save_review_status(st); print("Apply run recorded; checkmark cleared."); return
    ready = bool(st.get("reviewed_at"))
    print(json.dumps(dict(st, ready_to_apply=ready), indent=1))

# Job-application sites allowed to pull the user's resume / cover letter PDFs from this local server
ATS_ORIGINS = {"https://boards.greenhouse.io", "https://job-boards.greenhouse.io", "https://jobs.ashbyhq.com",
               "https://jobs.lever.co", "https://apply.workable.com"}

REVIEW_FIELDS = ["id", "company", "role", "status", "posting_url", "location", "work_mode", "comp_posted", "fit",
                 "fit_summary", "flags", "user_notes", "cover_letter_file", "resume_file", "posting_file", "discovered_at", "notes"]

def cmd_serve(a):
    import http.server, urllib.parse, webbrowser, threading, mimetypes
    page = os.path.join(ROOT, "review.html")
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *x): pass
        def allowed(self):
            """Only this computer may use the board: the Host must be this local server (blocks DNS-rebinding),
            and any page sending changes must be the board itself (blocks other websites posting to it)."""
            port = self.server.server_address[1]
            local = {"127.0.0.1:%d" % port, "localhost:%d" % port}
            if self.headers.get("Host", "") not in local: return False
            if self.command == "POST":
                o = self.headers.get("Origin")
                if o is not None and o not in {"http://" + h for h in local}: return False
                if not (self.headers.get("Content-Type", "").startswith("application/json")): return False
            return True
        def cors(self):
            o = self.headers.get("Origin", "")
            path = urllib.parse.urlparse(self.path).path
            # Job-application sites may fetch only your resume and cover-letter PDFs (to attach them), never your CRM data.
            if o in ATS_ORIGINS and (path.startswith("/files/") or path.startswith("/applications/") or path.startswith("/library/resumes/")):
                self.send_header("Access-Control-Allow-Origin", o)
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Vary", "Origin")
        def do_OPTIONS(self):
            if self.headers.get("Host", "") not in {"127.0.0.1:%d" % self.server.server_address[1], "localhost:%d" % self.server.server_address[1]}:
                return self.send(403, "forbidden", "text/plain")
            self.send_response(204); self.cors()
            self.send_header("Access-Control-Allow-Methods", "GET"); self.end_headers()
        def send(self, code, body, ctype="application/json"):
            if isinstance(body, str): body = body.encode()
            self.send_response(code); self.send_header("Content-Type", ctype); self.cors()
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            if not self.allowed(): return self.send(403, "forbidden", "text/plain")
            path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            if path == "/":
                return self.send(200, build_dashboard(conn()), "text/html; charset=utf-8")
            if path == "/review":
                return self.send(200, open(page, "rb").read(), "text/html; charset=utf-8")
            if path == "/api/data":
                c = conn()
                return self.send(200, json.dumps({"generated": now(),
                    "apps": rows(c, "SELECT * FROM applications ORDER BY updated_at DESC"),
                    "contacts": rows(c, "SELECT * FROM contacts ORDER BY name"),
                    "activities": rows(c, "SELECT * FROM activities ORDER BY date DESC, id DESC"),
                    "companies": rows(c, "SELECT * FROM companies ORDER BY open_roles DESC, name"),
                    "api_usage": api_usage(), "me": load_me()}))
            if path == "/api/queue":
                c = conn(); cols = ",".join(REVIEW_FIELDS)
                data = {"review": rows(c, "SELECT %s FROM applications WHERE status='To Review' ORDER BY CASE fit WHEN 'A' THEN 1 WHEN 'B' THEN 2 ELSE 3 END, id" % cols),
                        "approved": rows(c, "SELECT %s FROM applications WHERE status='Approved' ORDER BY id" % cols),
                        "skipped_today": rows(c, "SELECT %s FROM applications WHERE status='Skipped' AND substr(updated_at,1,10)=? ORDER BY id" % cols, today()),
                        "status": review_status()}
                return self.send(200, json.dumps(data))
            if path.startswith("/files/") or path.startswith("/applications/") or path.startswith("/library/resumes/"):
                rel = os.path.normpath(path[len("/files/"):] if path.startswith("/files/") else path.lstrip("/"))
                full = os.path.join(ROOT, rel)
                ok_dir = rel.startswith("applications" + os.sep) or rel.startswith(os.path.join("library", "resumes") + os.sep)
                if not ok_dir or not os.path.isfile(full):
                    return self.send(404, "not found", "text/plain")
                ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
                if full.endswith(".md"): ctype = "text/plain; charset=utf-8"
                return self.send(200, open(full, "rb").read(), ctype)
            self.send(404, "not found", "text/plain")
        def do_POST(self):
            if not self.allowed(): return self.send(403, json.dumps({"error": "forbidden"}))
            route = urllib.parse.urlparse(self.path).path
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if route == "/api/done":
                st = review_status(); st["reviewed_at"] = now() if body.get("done", True) else None
                save_review_status(st); return self.send(200, json.dumps(st))
            UPDATABLE = {"next_action", "next_action_date", "user_notes", "excitement", "rejection_reason", "offer_details", "apply_email", "mail_confirmed", "mail_reply", "skip_reason", "team_connected"}
            if route == "/api/update":
                aid = int(body["id"]); c = conn(); get_app(c, aid)
                f = {k: (v or "") for k, v in (body.get("fields") or {}).items() if k in UPDATABLE}
                cur = get_app(c, aid)
                for k in ("mail_confirmed", "mail_reply", "team_connected"):   # stamp/clear the date when the user ticks or unticks the box
                    if k in f and f[k] != (cur[k] or ""): f[k + "_at"] = today() if f[k] == "1" else ""
                if f: apply_app_update(c, aid, f); c.commit(); build_dashboard(c)
                return self.send(200, json.dumps({"ok": True}))
            if route == "/api/company":
                c = conn(); cid = int(body["id"]); f = {}
                if body.get("status") in COMPANY_STATUSES: f["status"] = body["status"]
                if "notes" in body: f["user_notes"] = (body.get("notes") or "").strip()
                if "rating" in body and str(body.get("rating") or "") in ("", "1", "2", "3", "4", "5"): f["rating"] = str(body.get("rating") or "")
                if f:
                    f["updated_at"] = now()
                    c.execute("UPDATE companies SET %s WHERE id=?" % ",".join(k + "=?" for k in f), list(f.values()) + [cid]); c.commit()
                return self.send(200, json.dumps({"ok": True}))
            if route == "/api/contact":
                c = conn(); aid = int(body["application_id"]); get_app(c, aid)
                f = {k: body.get(k) or "" for k in ["name", "title", "company", "email", "linkedin", "relationship"]}
                if not f["name"]: return self.send(400, json.dumps({"error": "name required"}))
                f["application_id"] = aid; f["created_at"] = f["updated_at"] = now()
                c.execute("INSERT INTO contacts(%s) VALUES(%s)" % (",".join(f), ",".join("?" * len(f))), list(f.values()))
                c.commit(); build_dashboard(c); return self.send(200, json.dumps({"ok": True}))
            if route == "/api/log":
                c = conn(); aid = int(body["id"]); get_app(c, aid)
                typ = body.get("type") if body.get("type") in ACTIVITY_TYPES else "note"
                log_activity(c, aid, typ, (body.get("summary") or "").strip(), body.get("date") or None)
                c.execute("UPDATE applications SET updated_at=? WHERE id=?", (now(), aid)); c.commit(); build_dashboard(c)
                return self.send(200, json.dumps({"ok": True}))
            if route == "/api/add":
                c = conn(); st = body.get("status") or "To Review"
                if st not in STATUSES: st = "To Review"
                f = {k: (body.get(k) or "").strip() for k in ["company", "role", "posting_url", "location"]}
                if not f["company"] or not f["role"]: return self.send(400, json.dumps({"error": "company and role required"}))
                f = {k: v for k, v in f.items() if v}; f.update(status=st, source="Added by you", discovered_at=today(), created_at=now(), updated_at=now())
                if st == "Applied": f["date_applied"] = today()
                cur = c.execute("INSERT INTO applications(%s) VALUES(%s)" % (",".join(f), ",".join("?" * len(f))), list(f.values()))
                aid = cur.lastrowid; folder = "applications/%03d_%s_%s" % (aid, slug(f["company"]), slug(f["role"]))
                os.makedirs(os.path.join(ROOT, folder), exist_ok=True)
                c.execute("UPDATE applications SET folder=? WHERE id=?", (folder, aid))
                log_activity(c, aid, "applied" if st == "Applied" else "note", "Added by you (%s)" % st)
                c.commit(); build_dashboard(c); return self.send(200, json.dumps({"ok": True, "id": aid}))
            if route == "/api/move":
                aid = int(body["id"]); c = conn(); app = get_app(c, aid); f = {}
                if body.get("status"):
                    f["status"] = body["status"]
                    if body["status"] == "Applied" and not app["resume_file"]:
                        f["resume_file"] = resume_file()
                if "notes" in body:
                    note = (body.get("notes") or "").strip()
                    if note != (app["user_notes"] or ""):
                        f["user_notes"] = note
                        if note: log_activity(c, aid, "note", "Note: " + note)
                if f: apply_app_update(c, aid, f); c.commit(); build_dashboard(c)
                return self.send(200, json.dumps({"ok": True}))
            if route != "/api/decide": return self.send(404, "{}")
            aid = int(body["id"]); dec = body.get("decision"); notes = (body.get("notes") or "").strip()
            c = conn(); get_app(c, aid); f = {}
            if dec == "approve": f["status"] = "Approved"
            elif dec == "applied":
                f["status"] = "Applied"; f["resume_file"] = get_app(c, aid)["resume_file"] or resume_file()
                log_activity(c, aid, "applied", "Applied manually")
            elif dec == "to_claude": f["status"] = "Approved"; f["manual_reason"] = ""
            elif dec == "skip": f["status"] = "Skipped"
            elif dec == "undo": f["status"] = "To Review"
            if notes or "notes" in body: f["user_notes"] = notes
            if notes: log_activity(c, aid, "note", "Note: " + notes)
            apply_app_update(c, aid, f); c.commit(); build_dashboard(c)
            self.send(200, json.dumps({"ok": True}))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
    url = "http://127.0.0.1:%d/" % a.port
    print("Gethired CRM running at %s  (close this window to stop)" % url)
    if not a.no_browser: threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass

def cmd_verify(a):
    """Check every open job is still on its company's board; record posted date; close jobs whose posting is gone."""
    import subprocess
    out = subprocess.run([sys.executable, os.path.join(ROOT, "feed", "jobfeed.py"), "--check-active"], capture_output=True, text=True)
    try: res = json.loads(out.stdout)
    except ValueError: sys.exit("Check failed: " + (out.stderr or out.stdout)[-400:])
    c = conn(); d = today()
    for x in res["still_open"]:
        f = {"verified_at": d}
        if x.get("posted_at"): f["posted_at"] = x["posted_at"]
        c.execute("UPDATE applications SET %s WHERE id=?" % ", ".join(k + "=?" for k in f), list(f.values()) + [x["id"]])
    for x in res["closed"]:
        apply_app_update(c, x["id"], {"status": "Skipped", "notes": "Posting closed (no longer on the company's job board, checked %s)" % d})
        log_activity(c, x["id"], "note", "Posting closed: removed from company job board")
    c.commit(); build_dashboard(c)
    print("Still open: %d · Closed and moved to Closed: %d · Can't check (LinkedIn etc.): %d" % (len(res["still_open"]), len(res["closed"]), len(res["cant_check"])))
    for x in res["closed"]: print("  CLOSED #%d %s" % (x["id"], x["job"]))
    for x in res["cant_check"]: print("  can't check #%d %s" % (x["id"], x["job"]))

def main():
    p = argparse.ArgumentParser(description="Gethired job-search CRM")
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("add", help="add an application: add COMPANY ROLE [key=value ...]")
    x.add_argument("company"); x.add_argument("role"); x.add_argument("fields", nargs="*"); x.set_defaults(fn=cmd_add)
    x = s.add_parser("set", help="update an application: set ID key=value ...")
    x.add_argument("id", type=int); x.add_argument("fields", nargs="+"); x.set_defaults(fn=cmd_set)
    x = s.add_parser("attach", help="copy a file into the application folder: attach ID resume|cover|posting|other PATH")
    x.add_argument("id", type=int); x.add_argument("kind", choices=["resume", "cover", "posting", "other"])
    x.add_argument("path"); x.add_argument("--version"); x.set_defaults(fn=cmd_attach)
    x = s.add_parser("mail", help="record a job-search inbox email: mail ID confirmation|reply [--date] [--thread URL] [--summary]")
    x.add_argument("id", type=int); x.add_argument("kind", choices=["confirmation", "reply"]); x.add_argument("--date"); x.add_argument("--thread"); x.add_argument("--summary"); x.add_argument("--sender"); x.add_argument("--replyable", choices=["yes", "no"]); x.set_defaults(fn=cmd_mail)
    x = s.add_parser("log", help="log an activity: log ID TYPE 'summary'")
    x.add_argument("id", type=int); x.add_argument("type"); x.add_argument("summary")
    x.add_argument("--date"); x.add_argument("--contact", type=int); x.add_argument("--outcome"); x.set_defaults(fn=cmd_log)
    x = s.add_parser("contact", help="contact add key=value ... | contact set ID key=value ... | contact list")
    x.add_argument("action", choices=["add", "set", "list"]); x.add_argument("fields", nargs="*"); x.set_defaults(fn=cmd_contact)
    x = s.add_parser("list", help="list applications"); x.add_argument("--status"); x.add_argument("--open", action="store_true"); x.set_defaults(fn=cmd_list)
    x = s.add_parser("show", help="show one application"); x.add_argument("id", type=int); x.set_defaults(fn=cmd_show)
    x = s.add_parser("due", help="follow-ups due + stale applications"); x.add_argument("--days", type=int, default=0); x.set_defaults(fn=cmd_due)
    s.add_parser("export", help="export CSVs to exports/").set_defaults(fn=cmd_export)
    s.add_parser("dashboard", help="regenerate dashboard.html").set_defaults(fn=cmd_dashboard)
    s.add_parser("usage", help="show usage left on each job-search API").set_defaults(fn=cmd_usage)
    s.add_parser("verify-postings", help="check open jobs are still live; record posted dates").set_defaults(fn=cmd_verify)
    x = s.add_parser("recon-import", help="add/refresh Recon companies from JSON"); x.add_argument("path"); x.set_defaults(fn=cmd_recon_import)
    x = s.add_parser("import-jobs", help="import job candidates JSON as To Review"); x.add_argument("path"); x.set_defaults(fn=cmd_import)
    x = s.add_parser("review-status", help="show the 'done reviewing' checkmark; --mark-applied after an apply run")
    x.add_argument("--mark-applied", action="store_true"); x.set_defaults(fn=cmd_review_status)
    x = s.add_parser("serve", help="open the review page (approve / skip / notes)"); x.add_argument("--port", type=int, default=8765)
    x.add_argument("--no-browser", action="store_true"); x.set_defaults(fn=cmd_serve)
    a = p.parse_args(); a.fn(a)

if __name__ == "__main__":
    main()
