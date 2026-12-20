"""Your search settings (feed/search.json), turned into the checks the feed and Recon use.

search.json fields (all blank until your AI sets them up with you):
  titles          job titles to look for, e.g. ["account executive", "sales development representative"]
  titles_exclude  words that rule a title out, e.g. ["director", "engineer", "intern"]
  country         two-letter country code for the job APIs, e.g. "CA", "US", "GB"
  country_name    the same country written out, e.g. "Canada"
  places          place names that count as "in your area": the country, regions, and every city within your
                  commute, e.g. ["Canada", "Ottawa", "Gatineau", "Kanata"]. Your AI turns "within 50 km of Ottawa" into this list.
  work_setup      any of "remote", "hybrid", "onsite"
  commute, travel plain-language notes for your AI, e.g. "within 50 km of Ottawa", "up to 20%"
  exclude_if_posting_mentions  phrases that drop a job if they appear in the posting, e.g. ["fluent french required"]
  max_age_days    only jobs posted within this many days
"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))

def load():
    p = os.path.join(HERE, "search.json")
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return {}

S = load()
def _rx(words, whole=True):
    words = [w.strip() for w in (words or []) if w and w.strip()]
    if not words: return None
    return re.compile("|".join((r"\b%s\b" if whole else "%s") % re.escape(w) for w in words), re.I)

TITLES = _rx(S.get("titles"))
TITLES_OUT = _rx(S.get("titles_exclude"))
PLACES = _rx(S.get("places"), whole=False)
EXCLUDE_TEXT = _rx(S.get("exclude_if_posting_mentions"), whole=False)
SETUP = {w.lower() for w in S.get("work_setup") or []}
MAX_AGE_DAYS = int(S.get("max_age_days") or 14)
COUNTRY = (S.get("country") or "").upper()
COUNTRY_NAME = S.get("country_name") or ""

def ready():
    """True once the search has been set up (at least titles and places)."""
    return bool(TITLES and PLACES)

NOT_READY = ("Your search settings are blank. Ask your AI: \"Read playbook/build-your-search.md and set up my search\" "
             "(it fills in feed/search.json with you).")

def title_ok(title):
    t = title or ""
    return bool(TITLES and TITLES.search(t)) and not (TITLES_OUT and TITLES_OUT.search(t))

def excluded(text):
    return bool(EXCLUDE_TEXT and EXCLUDE_TEXT.search(text or ""))

VAGUE = re.compile(r"^\s*(remote|hybrid|distributed|in-office|onsite|on-site|flexible|anywhere)([;,/ ]+(remote|hybrid|distributed|in-office|onsite|on-site|flexible|anywhere))*\s*$", re.I)
def in_area(loc, txt=""):
    """The location names one of your places, or says only 'Remote'/'Hybrid' and the posting names one of your places."""
    if not PLACES: return False
    if PLACES.search(loc or ""): return True
    return bool(VAGUE.match(loc or "") and PLACES.search((txt or "")[:2500]))

REMOTE = re.compile(r"\bremote\b|work from home|wfh|home[- ]based|distributed", re.I)
HYBRID = re.compile(r"\bhybrid\b", re.I)
ONSITE = re.compile(r"on-?site|in[- ]office|office-based", re.I)
def setup_ok(loc, txt=""):
    """Does the job's work setup match yours? Uses the location first, then the start of the posting."""
    if not SETUP: return True
    loc, head = loc or "", (txt or "")[:3000]
    if REMOTE.search(loc) and not HYBRID.search(loc): mode = "remote"
    elif HYBRID.search(loc): mode = "hybrid"
    elif ONSITE.search(loc): mode = "onsite"
    elif HYBRID.search(head[:1500]): mode = "hybrid"
    elif REMOTE.search(head): mode = "remote"
    else: mode = "onsite"
    return mode in SETUP
