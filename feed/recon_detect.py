"""Find job boards (Greenhouse / Lever / Ashby / BambooHR) for Recon companies that have none yet. Free.
Run: python3 feed/recon_detect.py"""
import os, sys, re, sqlite3, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); import jobfeed as J
def slugs(name):
    n = re.sub(r"\(.*?\)", "", name.lower()); n = re.sub(r"\b(inc|ltd|corp|canada|technologies|technology|software|solutions|group)\b", "", n)
    a = re.sub(r"[^a-z0-9]", "", n); b = re.sub(r"[^a-z0-9]+", "-", n).strip("-"); full = re.sub(r"[^a-z0-9]", "", name.lower())
    return [s for s in dict.fromkeys([a, b, full]) if s]
def probe(row):
    for s in slugs(row["name"]):
        for ats in ("greenhouse", "ashby", "lever", "bamboohr"):
            try:
                jobs = list(J.FETCH[ats]({"name": row["name"], "slug": s, "ats": ats}))
                if jobs: return row, ats, s, len(jobs)
            except Exception: pass
    return row, None, None, 0
def main():
    c = sqlite3.connect(os.path.join(ROOT, "gethired.db")); c.row_factory = sqlite3.Row; c.execute("PRAGMA journal_mode=MEMORY")
    # names that matched someone else's board before (wrong company): never auto-match these
    SKIP = set()   # add company names here that matched the wrong board before
    rows = [dict(r) for r in c.execute("SELECT id,name FROM companies WHERE ats IS NULL OR ats=''") if r["name"] not in SKIP]
    with cf.ThreadPoolExecutor(24) as ex: res = list(ex.map(probe, rows))
    found = [(r, a, s, n) for r, a, s, n in res if a]
    for r, a, s, n in found:
        c.execute("UPDATE companies SET ats=?, slug=?, check_method='daily (automatic)', status=CASE WHEN status='Careers page to find' THEN 'Watching' ELSE status END WHERE id=?", (a, s, r["id"]))
    c.commit()
    print("Boards found for %d of %d companies:" % (len(found), len(rows)))
    for r, a, s, n in found: print("  %s -> %s/%s (%d postings)" % (r["name"], a, s, n))
if __name__ == "__main__": main()
