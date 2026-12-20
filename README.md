# Gethired: a job-search organizer that puts your next steps in front of you

## What this is
Gethired is an organizational and tracking tool for a job search. It keeps every job, application, email and contact in one place, and it puts your next steps in front of you, so you always know what to do today: which interviews to prepare for, which jobs to apply to, who to follow up with, and which opportunities to review.

I built it to run my own search. It lives on my computer, and an AI assistant (I use Claude, from Anthropic) handles the busywork in the background, while I make every decision:

- **Finds jobs:** pulls new postings from the company job boards I picked (214 of them) and three job-data APIs, filters out anything that breaks my rules (for example, not fully remote), and grades the rest A/B/C for fit. Nothing moves forward until I approve it.
- **Drafts cover letters:** one page, built from the actual posting and my resume only, saved as a PDF on each job.
- **Keeps the tracker current from my inbox:** logs application confirmations and replies against the right job, and only sets an email follow-up when a real person can reply.
- **Finds the hiring team:** the likely hiring manager and recruiter for each application, with a ready-to-paste LinkedIn connection note. I do all outreach myself.
- **Shows it all on one board:** Pipeline, Follow-ups, Scorecard and Recon (companies I'm watching), topped by a "Your next 3 moves" bar.

**How it splits the work:** you keep your own progress on the board, and your AI assistant runs the processes that bring in new information when you ask it to. The board has no "refresh" or "find jobs" button; you ask your AI in plain words. Everything runs on your own computer.

### Pipeline
Your whole search on one board, from new opportunities through to offers. "Your next 3 moves" at the top and the "Today" counts tell you what needs you right now.
![Pipeline](docs/screenshots/pipeline.png)

### Follow-ups
Email follow-ups only where a person can reply, and the hiring team for each application with a ready-to-paste LinkedIn note.
![Follow-ups](docs/screenshots/followups.png)

### Scorecard
Applications, replies and interviews by week, fit grade and source, plus the reasons you pass on jobs.
![Scorecard](docs/screenshots/scorecard.png)

### Recon
Companies you're watching, with your star rating and the AI's pick based on open roles that fit your search.
![Recon](docs/screenshots/recon.png)

_Screenshots use made-up demo data._

## How I built it
I designed the workflow and the rules, and directed Claude to write and test the code. The agent runs the daily process from a written playbook (`playbook/`) built from my rules and refined as I used it.

**Built with:** Python and SQLite (CRM engine and local web server), JavaScript and HTML (the board), REST APIs (job data, Gmail, Apollo), and Claude as the AI agent running the daily workflow.

## A starting point, not a finished product
I built Gethired around my own search. The copy here starts blank: no job titles, places or companies of mine. Shape it to your own job hunt by asking your AI assistant: describe what you want changed, and it edits the code and the playbook for you. Some ideas:

- **Your search:** your AI sets your job titles, places and work setup with you (`feed/search.json`) and builds your list of company job boards (`feed/companies.json`). Change either any time.
- **Your cover-letter style:** the included format is just the one I settled on. Share a letter you've written or describe how you want to come across, and work on a draft with your AI until it sounds like you. It saves the style in `playbook/cover-letter-rules.md` and uses it from then on.
- **Your rules:** edit the files in `playbook/` so your AI works the way you do: how it grades fit, what it drops, how it writes.
- **More sources and features:** another job API or job-board type (`feed/jobfeed.py`), new columns or tabs (`crm.py`, `dashboard_template.html`), salary research, thank-you notes after interviews, a weekly report.

If you build something useful on top of it, share it back.

## Set it up
**What it needs:**
- A Mac or Windows PC.
- An AI assistant that can work with the files on your computer and run commands. I built and run it with Claude in Cowork, which needs a paid Claude subscription (I use the Pro plan). The playbook is plain written instructions, so other assistants with file access should be able to follow it, but I've only tested it with Claude.
- **For the inbox check and hiring-team names, your AI also needs access to your email (Gmail) and to Apollo.** In Claude these are connectors you switch on. Without them, everything else still works; you just log replies yourself and skip the hiring-team names.
- Everything else can be free: the job-data APIs and Apollo are optional and all have free tiers.

### Easy setup: let your AI do it
1. **Download** this repo (green **Code** button → **Download ZIP**), unzip it, and put the folder somewhere you'll keep it, like your Desktop.
2. Open the folder in your AI assistant (in Claude: start a **Cowork** task and add this folder).
3. Tell it:
   > Read playbook/README.md and set this up for me.

   It checks what's installed and walks you through anything missing, creates your `config.json`, asks for your resume, works out your cover-letter style with you, and interviews you to build your search. It shows you everything before you start.
4. Optional: connect your email (use a separate job-search inbox) and Apollo.
5. Open the board: on a Mac double-click `Open CRM.command` (the first time, right-click → Open); on Windows double-click `Open CRM.bat` (if you see "Windows protected your PC", click **More info → Run anyway**). It opens at http://127.0.0.1:8765.

### Manual setup
1. Install Python 3.9+ (on Windows, from python.org with **Add python.exe to PATH** ticked). For cover letters, also install Node.js and LibreOffice, then run `npm install` in this folder.
2. Copy `config.example.json` to `config.json` and fill in your name, location, phone, job-search email, LinkedIn and `resume_file`.
3. Save your resume PDF in `library/resumes/` under that file name (the name recruiters will see).
4. Fill in `playbook/my-profile.md` (what you're looking for and your rules) and `playbook/my-facts.md` (the only facts your AI may use about you, beyond your resume).
5. Build your search in `feed/search.json` (see `playbook/build-your-search.md`) and add company job boards to `feed/companies.json`. To use a job API, save its key as a one-line file in `feed/` (`theirstack.key`, `jsearch.key` or `fantastic.key`); spending caps are in each API's settings file.
6. Open the board as in step 5 above.

## Using it day to day
**You keep your own progress on the board:** approve or skip opportunities, mark jobs applied, move them to interviewing or offer, log rejections, add notes, and tick **Connected on LinkedIn** when you've connected.

**Your AI brings in new information when you ask.** The board can't call your AI, so nothing new appears until you ask; reload the board's browser tab when it's done. To have it happen automatically, use a scheduled task if your AI app has them (Claude Cowork does), for example every weekday morning.

Things to ask your AI:
- **"Find more jobs"**: runs the feed, judges each job against your profile, and adds the keepers to **Opportunities** with a fit grade (A/B/C) and a cover letter attached.
- **"Check email and update the CRM"**: logs confirmations and replies, and adds jobs you applied to on your own.
- **"Find the hiring team for <company>"**: adds names to the job's Follow-ups row, each with a **Copy note** button for your LinkedIn connection request.
- **"Find new companies to watch"**: adds companies in your field and area to **Recon**, with their job boards, so future searches cover them.
- **"Write a cover letter for <link>"**: drafted in your style, then fact-checked against your resume and facts before it's saved.
- **"Help me answer this question: <question>"**: starts from your approved answers in `playbook/answer-bank.md` and tailors them to the job.
- **"Prep me for my interview with <company>"**: a one-page prep sheet (this also happens automatically when a job moves to interviewing).

**About the "AI is applying" column:** most job sites need you to apply yourself. They ask for an account, a CAPTCHA, or answers only you can give, and your AI stops at all of those. Where it helps is a posting that lists a real hiring manager's or recruiter's email: your AI drafts the application email with your resume and cover letter attached, for you to review and send. Expect most approved jobs to land in **My to-do** with the cover letter ready, and collapse the column if you don't use it.

**Good to know:**
- If the board looks out of date after an update, close the Terminal or Command Prompt window it opened and open it again.
- LinkedIn limits personalized connection notes on free accounts. If "Add a note" is blocked, connect without one and send the note as a message once they accept.
- The job APIs never spend more than the caps in their settings files, and the free tiers of TheirStack and JSearch reset monthly.

## What's in the folder
| Path | What it is |
|---|---|
| `crm.py` | The CRM engine and local web server (SQLite database `gethired.db`, created on first run) |
| `dashboard_template.html` | The board |
| `feed/search.json` | Your search: titles, places, work setup (blank until set up) |
| `feed/jobfeed.py` | Job feed: company boards (Greenhouse, Lever, Ashby, BambooHR, Workday, UltiPro) plus TheirStack, JSearch and Fantastic.jobs |
| `feed/recon_refresh.py`, `feed/recon_detect.py` | Recon: watch companies and count roles that fit you |
| `tools/build_cover_letters.js` | Builds one-page cover letters with your header |
| `AGENTS.md` | Tells any AI assistant that opens the folder to read the playbook |
| `playbook/` | Your AI's operating manual: setup, building your search, the daily run, cover letters, the answer bank, applying, your profile and facts |

## Commands
```
python3 crm.py serve                    # the board (Open CRM.command does this)
python3 crm.py add "Company" "Role" status=Applied posting_url=...
python3 crm.py set 12 status=Interviewing next_action="Prep panel" next_action_date=2027-01-10
python3 crm.py attach 12 cover path/to/CoverLetter.pdf --version v1
python3 crm.py contact add name="Jane D." title=Recruiter company=Acme relationship=recruiter application_id=12
python3 crm.py mail 12 confirmation --sender no-reply@acme.com --replyable no
python3 crm.py import-jobs feed/candidates.json
python3 crm.py list --open | due --days 7 | export | usage
python3 feed/jobfeed.py --usage          # API usage left, spends nothing
python3 feed/jobfeed.py --only boards    # run one source
```

## Privacy
Everything runs on your own computer. Your database, applications, resumes, cover letters, API keys, inbox history and `config.json` are all listed in `.gitignore`, so they stay on your machine even if you fork and push this repo. Your AI only reads the inbox you connect; use a separate job-search email.

## License
MIT: free to use, copy, change and share, with no warranty and no liability. See `LICENSE`.
