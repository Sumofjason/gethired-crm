# Gethired: a job-search organizer that puts your next steps in front of you

## What this is
Gethired is an organizational and tracking tool for a job search. It keeps every job, application, email and contact in one place, and it puts your next steps in front of you, so you always know what to do today: which interviews to prepare for, which jobs to apply to, who to follow up with, and which opportunities to review.

I built it to run my own search. It lives on my computer, and an AI assistant (I use Claude, from Anthropic) handles the busywork in the background, while I make every decision:

- **Finds jobs:** pulls new postings from the company job boards I picked (214 of them) and three job-data APIs, filters out anything that breaks my rules (for example, not fully remote), and grades the rest A/B/C for fit. Nothing moves forward until I approve it.
- **Drafts cover letters:** one page, built from the actual posting and my resume only, saved as a PDF on each job.
- **Keeps the tracker current from my inbox:** logs application confirmations and replies against the right job, and only sets an email follow-up when a real person can reply.
- **Finds the hiring team:** the likely hiring manager and recruiter for each application, with a ready-to-paste LinkedIn connection note. I do all outreach myself.
- **Shows it all on one board:** Pipeline, Follow-ups, Scorecard and Recon (companies I'm watching), topped by a "Your next 3 moves" bar.

**You run it by talking to your AI assistant.** The board shows where everything stands and lets you approve, skip, move and tick things off, but it has no "refresh" or "find jobs" button. New jobs, inbox updates, cover letters, hiring teams and any change to how the tool works all happen by asking your AI assistant, in plain words.

If you use it yourself, it runs entirely on your own computer: your data, API keys and resume stay there and never go into this repo.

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
Companies you're watching, with your star rating and the AI's pick based on remote roles that fit.
![Recon](docs/screenshots/recon.png)

_Screenshots use made-up demo data._

## How I built it
I designed the workflow and the rules, and directed Claude to write and test the code. The agent runs the daily process from a written playbook (`playbook/`) built from my rules and refined as I used it.

**Built with:** Python and SQLite (CRM engine and local web server), JavaScript and HTML (the board), REST APIs (job data, Gmail, Apollo), and Claude as the AI agent running the daily workflow.

## A starting point, not a finished product
I built Gethired around my own search. The copy here starts blank: no job titles, places or companies of mine. Treat it as an easy starting point and shape it to your own job hunt. The simplest way is to ask your AI assistant: describe what you want changed, and it can edit the code and the playbook for you.

Some ideas:
- **Your field and location:** your AI sets your job titles, places and work setup with you in `feed/search.json`; change them any time.
- **Your companies:** your AI builds your list of company job boards in `feed/companies.json` from your field and area; add or remove any.
- **More job sources:** add another job API or a new job-board type alongside the existing ones in `feed/jobfeed.py`.
- **Your own columns and stages:** add pipeline stages, fields or tabs in `crm.py` and `dashboard_template.html`.
- **Your own cover-letter style:** the included letter format is just the one I settled on. Make the letters sound like you: share a letter you've written before or describe how you want to come across, and work with your AI on a draft until it feels right. Your AI saves the style in `playbook/cover-letter-rules.md` and uses it for every letter after that.
- **Your own rules for your AI:** edit the files in `playbook/` so the agent works the way you do, for example how it grades fit, what it drops, or how your cover letters read.
- **New tools:** interview-prep sheets, salary research, thank-you notes after interviews, or a weekly report.

If you build something useful on top of it, share it back.

## Set it up
**What it needs:** a Mac or Windows PC and an AI assistant that can work with the files on your computer and run commands. I built and run it with Claude in Cowork, which needs a paid Claude subscription (I use the Pro plan). The playbook is plain written instructions, so other AI assistants with file access should be able to follow it too, but I've only tested it with Claude. Everything else can be free: the job-data APIs and Apollo are optional and all have free tiers.

### Easy setup: let your AI do it
1. **Download** this repo (green **Code** button → **Download ZIP**), unzip it, and put the folder somewhere you'll keep it, like your Desktop.
2. Open the folder in your AI assistant (in Claude: start a **Cowork** task and add this folder).
3. Tell it:
   > Read playbook/README.md and set this up for me.

Your AI checks what's installed and walks you through anything missing, creates your `config.json`, asks for your resume, and interviews you to fill in your profile and search settings. It shows you everything it set up before you start.

4. Connect the **Gmail** connector (use a separate job-search inbox) and, if you want hiring-team names, the **Apollo** connector. Both are optional.
5. Open the board: on a Mac double-click `Open CRM.command`, on Windows double-click `Open CRM.bat`. It opens at http://127.0.0.1:8765.

### Manual setup (if you'd rather do it yourself)
1. Install Python 3.9+. For cover letters also install Node.js and LibreOffice, then run `npm install` in this folder.
2. Copy `config.example.json` to `config.json` and fill in your name, location, phone, job-search email, LinkedIn and `resume_file`. These go in your cover-letter header and LinkedIn connection notes. `config.json` is never uploaded.
3. Save your resume PDF in `library/resumes/` under the file name you set in `resume_file` (name it the way you want recruiters to see it).
4. Fill in `playbook/my-profile.md` (what you're looking for and your rules) and `playbook/my-facts.md` (the facts your AI may use about you). Your AI writes only from these and your resume.
5. Your search: fill in `feed/search.json` (titles, country, places, work setup; see `playbook/build-your-search.md`) and add company job boards to `feed/companies.json` (free to poll). API caps are in `feed/theirstack.json`, `feed/jsearch.json` and `feed/fantastic.json`. To use an API, save its key as a one-line file: `feed/theirstack.key`, `feed/jsearch.key`, `feed/fantastic.key`. Keys are never uploaded.
6. Open the board with `Open CRM.command` (Mac; first time right-click → Open) or `Open CRM.bat` (Windows; if you see "Windows protected your PC", click **More info → Run anyway**, and install Python from python.org with **Add python.exe to PATH** ticked). If the board looks out of date after an update, close the Terminal or Command Prompt window it opened and double-click again.

## Using it day to day
**The board is for seeing and deciding; your AI does the updating.** The board can't call your AI, so nothing new appears on it until you ask. Reload the board's browser tab after your AI finishes to see the changes. If you'd like it to happen without asking, set up a scheduled task in your AI app if it has one (Claude Cowork does), for example every weekday morning, that tells it to run the daily routine.

Things to say to your AI:
- **"Find more jobs"**: runs the feed, judges each job against your profile, adds the keepers to **Opportunities** with a fit grade (A/B/C) and a cover letter attached.
- **"Check email and update the CRM"**: logs confirmations and replies, and adds jobs you applied to on your own.
- **"Find the hiring team for <company>"**: adds names to the job's Follow-ups row, each with a **Copy note** button for your LinkedIn connection request.
- **"Write a cover letter for <link>"**: drafted in your style, then fact-checked against your resume and facts before it's saved.
- **"Help me answer this question: <question>"**: starts from your saved answers in `playbook/answer-bank.md` and tailors them to the job.
- **"Prep me for my interview with <company>"**: a one-page prep sheet on the job (it also happens automatically when a job moves to interviewing).
- **"Find new companies to watch"**: adds companies in your field and area to **Recon**, with their job boards, so future searches cover them.

**A note on the "AI is applying" column:** in practice, most job sites need you to apply yourself. They ask you to create an account, solve a CAPTCHA, or answer questions only you can answer, and your AI stops at all of those. Where it does help is when a posting lists a real hiring manager's or recruiter's email: your AI can draft the application email with your resume and cover letter attached, for you to review and send. Expect most approved jobs to land in **My to-do** with the cover letter ready, and collapse the column if you don't use it.

**You keep your own progress on the board:** mark jobs applied, move them to interviewing or offer, log rejections, add notes, approve or skip opportunities, and tick **Connected on LinkedIn** when you've connected. Your AI's job is to run the processes that bring in new information: new jobs and companies, inbox updates, and hiring-team names for LinkedIn.

## What's in the folder
| Path | What it is |
|---|---|
| `crm.py` | The CRM engine and local web server (SQLite database `gethired.db`, created on first run) |
| `dashboard_template.html` | The board |
| `feed/search.json` | Your search: titles, places, work setup (blank until set up) |
| `feed/jobfeed.py` | Job feed: company boards (Greenhouse, Lever, Ashby, BambooHR, Workday, UltiPro) plus TheirStack, JSearch and Fantastic.jobs, each with its own usage cap |
| `feed/recon_refresh.py`, `feed/recon_detect.py` | Recon: watch companies and count roles that fit you |
| `tools/build_cover_letters.js` | Builds one-page cover letters with your header |
| `AGENTS.md` | Tells any AI assistant that opens the folder to read the playbook |
| `playbook/` | Your AI's operating manual: daily run, cover-letter rules, applying, your profile and facts |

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
Your database, applications, resumes, cover letters, API keys, inbox history and `config.json` are all listed in `.gitignore`, so they stay on your machine even if you fork and push this repo. Your AI only reads the inbox you connect; use a separate job-search email.

## Notes
- Out of the box the search settings are blank. Your AI sets them up with you from your resume, where you live, and how you want to work (`playbook/build-your-search.md`).
- LinkedIn limits personalized connection notes on free accounts. If "Add a note" is blocked, connect without one and send the note as a message once they accept.
- Free API tiers reset monthly (TheirStack, JSearch). The feed never spends more than the caps in each settings file.

## License
MIT: free to use, copy, change and share, with no warranty and no liability. See `LICENSE`.
