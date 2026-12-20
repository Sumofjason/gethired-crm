"""Refresh the CRM's Recon companies (free: reads company job boards only). Run: python3 feed/recon_refresh.py
For each company with a readable board it records:
  open_roles / roles  - open roles that match your search titles AND your area and work setup (feed/search.json)
  remote_share        - share of the company's postings in your area (any job) that mention remote work
  claude_rec / claude_why - Your AI's recommendation: Recommended / Maybe / Unlikely / Can't tell, with the reason
and flags general-application postings ("General application to send")."""
import os, sys, re, json, sqlite3, datetime as dt, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import jobfeed as J
import search_settings as SS   # your titles, places and work setup (feed/search.json)
GEN = re.compile(r"general application|future (opportunit|opening)|talent (pool|community|network)|open application|don.t see|expression of interest|candidature spontan", re.I)
GENERIC = re.compile(r"^(general application|join our talent community|don.t see a role that fits\??|future opportunities( at \w+)?|expression of interest)$", re.I)
REMOTE = SS.REMOTE

def fits_work_setup(j):
    loc, txt = j.get("location") or "", j.get("posting_text") or ""
    return SS.in_area(loc, txt) and not SS.excluded(txt) and SS.setup_ok(loc, txt)

def scan(row):
    fit, gens, area, area_remote, area_fit = [], [], 0, 0, 0
    try:
        for j in J.FETCH[row["ats"]]({"name": row["name"], "ats": row["ats"], "slug": row["slug"]}):
            t, loc, txt = j["role"], j.get("location") or "", j.get("posting_text") or ""
            if GEN.search(t): gens.append(j)
            if SS.in_area(loc, txt):
                area += 1
                if REMOTE.search(loc) or re.search("distributed", loc, re.I) or REMOTE.search(txt[:3000]): area_remote += 1
                if SS.TITLES and SS.TITLES.search(t): area_fit += 1
            if SS.title_ok(t) and fits_work_setup(j):
                fit.append("%s (%s)" % (t, loc[:40]))
    except Exception: return row, None
    best = [g for g in gens if SS.TITLES and SS.TITLES.search(g["role"])] or [g for g in gens if GENERIC.match(g["role"].strip())]
    return row, dict(fit=fit, gen=best[0] if best else None, area=area, remote=area_remote, sales=area_fit)

def recommend(row, r, history):
    """Your AI's call on whether this company is likely to have a role that fits your search titles, area and work setup."""
    h = history.get(row["name"].lower(), {})
    if r is None:
        why = "No readable job board yet, so open roles can't be checked automatically."
        if h.get("good"): return "Maybe", why + " It has posted roles that fit you before (%s)." % h["good"]
        return "Can't tell", why
    share = (r["remote"] / r["area"]) if r["area"] else 0
    if r["fit"]:
        return "Recommended", "%d role%s that fit%s your resume and work setup open now." % (len(r["fit"]), "s" if len(r["fit"]) > 1 else "", "" if len(r["fit"]) > 1 else "s")
    if r["area"] and share >= 0.4 and r["sales"]:
        return "Recommended", "Hires for your kind of role in your area and %d%% of its postings there are remote; no fitting role open this moment." % round(100 * share)
    if h.get("good") and r["area"]:
        return "Maybe", "Posted roles that fit you before (%s); nothing fitting open now." % h["good"]
    if r["area"] and share >= 0.4:
        return "Maybe", "%d%% of its postings in your area are remote, but none of your kind of role open now." % round(100 * share)
    if r["area"] and r["sales"]:
        return "Maybe", "Hires for your kind of role in your area, but mostly on-site (%d%% of postings there remote)." % round(100 * share)
    if r["area"]:
        return "Unlikely", "Hiring in your area right now is outside your kind of role, and mostly on-site."
    return "Unlikely", "No roles posted in your area right now."

def history_map(c):
    """Companies where the user already had A/B-fit roles in the CRM."""
    out = {}
    for name, role, fit in c.execute("SELECT company, role, fit FROM applications WHERE fit IN ('A','B')"):
        out.setdefault(name.lower(), {}).setdefault("roles", []).append(role)
    for k, v in out.items(): v["good"] = "; ".join(v["roles"][:2])
    return out

def main():
    if not SS.ready(): print(SS.NOT_READY); return
    c = sqlite3.connect(os.path.join(ROOT, "gethired.db")); c.row_factory = sqlite3.Row; c.execute("PRAGMA journal_mode=MEMORY")
    have = {r[1] for r in c.execute("PRAGMA table_info(companies)")}
    for col in ("remote_share", "claude_rec", "claude_why"):
        if col not in have: c.execute("ALTER TABLE companies ADD COLUMN %s TEXT" % col)
    rows = [dict(r) for r in c.execute("SELECT id,name,ats,slug,status FROM companies")]
    readable = [r for r in rows if r["ats"] in ("greenhouse", "ashby", "lever", "bamboohr") and r["slug"]]
    with cf.ThreadPoolExecutor(20) as ex: res = dict((row["id"], r) for row, r in ex.map(scan, readable))
    hist = history_map(c); today = dt.date.today().isoformat(); failed, newgen = [], []
    for row in rows:
        r = res.get(row["id"]) if row in readable else None
        if row in readable and r is None: failed.append(row["name"])
        rec, why = recommend(row, r, hist)
        f = {"claude_rec": rec, "claude_why": why}
        if r is not None:
            f.update(open_roles=len(r["fit"]), roles="; ".join(r["fit"][:8]), last_checked=today, check_method="daily (automatic)",
                     remote_share=str(round(100 * r["remote"] / r["area"])) if r["area"] else "")
            g = r["gen"]
            if g:
                f["gen_title"], f["gen_url"] = g["role"], g["posting_url"]
                if row["status"] in ("Watching", "Careers page to find"): f["status"] = "General application to send"; newgen.append(row["name"])
        c.execute("UPDATE companies SET %s WHERE id=?" % ",".join(k + "=?" for k in f), list(f.values()) + [row["id"]])
    c.commit()
    from collections import Counter
    print("Recon refreshed: %d boards read, %d with fitting roles open" % (len(readable) - len(failed), sum(1 for r in res.values() if r and r["fit"])))
    print("Your AI recommends:", dict(Counter(x[0] for x in c.execute("SELECT claude_rec FROM companies"))))
    if newgen: print("New general applications to send: " + ", ".join(newgen))
    if failed: print("Couldn't read: " + ", ".join(failed))
if __name__ == "__main__": main()
