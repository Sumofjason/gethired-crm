"""Usage tracking for the paid/limited job-search APIs.

Each API keeps its own usage file (theirstack_usage.json, jsearch_usage.json, fantastic_usage.json).
Every call is also appended to api_log.json (date, api, account, units spent, jobs returned).
summary() is what the CRM board and `crm.py usage` show: used / cap / left for each API, separately.
Keys are never read here.
"""
import datetime as dt, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "api_log.json")

def _load(name, default):
    p = os.path.join(HERE, name)
    try: return json.load(open(p))
    except Exception: return default

def log_call(api, units, jobs, account="", note=""):
    """Append one API call to api_log.json (kept to the last 1000 calls)."""
    log = _load("api_log.json", [])
    log.append({"at": dt.datetime.now().isoformat(timespec="seconds"), "api": api, "account": account,
                "units": units, "jobs": jobs, "note": note})
    json.dump(log[-1000:], open(LOG, "w"), indent=1)

def _last_call(api, account=""):
    for e in reversed(_load("api_log.json", [])):
        if e.get("api") == api and e.get("account", "") == account: return e.get("at", "")[:10]
    return ""

def summary():
    month = dt.date.today().strftime("%Y-%m"); out = []
    ts, tsu = _load("theirstack.json", None), _load("theirstack_usage.json", {})
    if ts:
        for key, tag, label in (("theirstack.key", "", "TheirStack (main)"), ("theirstack2.key", "#2", "TheirStack (backup)")):
            if not os.path.exists(os.path.join(HERE, key)): continue
            used = tsu.get(month + tag, 0); cap = ts["monthly_cap"]
            out.append({"api": label, "unit": "credits", "period": "this month", "used": used, "cap": cap,
                        "left": max(cap - used, 0), "plan_limit": 350, "last_call": _last_call("theirstack", tag or "main"),
                        "note": "used only after main hits its cap" if tag else "1 credit per job returned; max %d a day" % ts["daily_cap"]})
    js, jsu = _load("jsearch.json", None), _load("jsearch_usage.json", {})
    if js and os.path.exists(os.path.join(HERE, "jsearch.key")):
        used = jsu.get(month, 0); cap = js["monthly_cap"]
        out.append({"api": "JSearch", "unit": "requests", "period": "this month", "used": used, "cap": cap,
                    "left": max(cap - used, 0), "plan_limit": 200, "last_call": _last_call("jsearch"),
                    "note": "1 request per search (~10 jobs); %d searches a day" % len(js["queries"])})
    fj, fju = _load("fantastic.json", None), _load("fantastic_usage.json", {"jobs": 0, "requests": 0})
    if fj and os.path.exists(os.path.join(HERE, "fantastic.key")):
        ends = fj.get("trial_ends", ""); days = (dt.date.fromisoformat(ends) - dt.date.today()).days if ends else None
        ended = days is not None and days < 0
        out.append({"api": "Fantastic.jobs", "unit": "jobs", "period": "whole trial", "used": fju.get("jobs", 0), "cap": fj["total_job_cap"],
                    "left": 0 if ended else max(fj["total_job_cap"] - fju.get("jobs", 0), 0), "plan_limit": 500,
                    "requests_used": fju.get("requests", 0), "requests_cap": fj["total_request_cap"],
                    "server_left": fju.get("server_jobs_left"), "last_call": _last_call("fantastic"),
                    "note": ("trial ended %s" % ends) if ended else "trial ends %s (%d days); %d/%d requests used" % (ends, days, fju.get("requests", 0), fj["total_request_cap"])})
    return out

if __name__ == "__main__":
    for r in summary():
        print("%-20s %4d of %4d %s used %s -> %4d left   (%s; last call %s)" % (r["api"], r["used"], r["cap"], r["unit"], r["period"], r["left"], r["note"], r["last_call"] or "never"))
