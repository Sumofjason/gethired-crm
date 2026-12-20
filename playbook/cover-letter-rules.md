# Cover letter rules (for the AI assistant)

## The user's own style (do this first)
The structure below is a starting point, not a rule. Before writing letters for a new user, work out their style with them:
- Ask for a cover letter they've written and liked, or how they want to come across (formal or casual, short or detailed, bullets or paragraphs).
- Draft one letter for a real posting in that style, then revise it with them until they're happy with it.
- Save what you agreed below under **My style** (tone, length, structure, phrases to use or avoid) and follow it for every letter. Update it whenever they ask for a change.

### My style
_(empty until the user and the AI agree on it)_

## Procedure
1. **Get the posting.** Fetch the full posting text: responsibilities, requirements, nice-to-haves, location, comp. Note the date of the copy and whether it looks live. If it can't be fetched, tell the user. Don't write from the title.
2. **List requirements word for word.** Mark each as **have** / **partial** / **don't have**, using only the user's resume, my-facts.md and what they've said in chat.
3. **Find the role's centre of gravity:** new business vs. expansion/renewal, segment (SMB / mid-market / enterprise), buyer (IT, DevOps, finance, exec), technical depth. Lead with the matching experience.
4. **Pick 3–4 strongest matches** and write one proof line each with an approved number or fact.
5. **Handle gaps:**
   - A **must-have** the user lacks, which an interviewer will spot: one honest sentence plus how they'd close it.
   - A **nice-to-have** they lack: leave it out.
6. **Draft** to the structure below.
7. **Fact-check pass (separate from writing).** Re-read the finished letter as a reviewer, not the writer. For every sentence that claims something about the user, find the line in their resume or `my-facts.md` that supports it. Delete or rewrite anything you can't trace, including numbers, tools, titles, industries and "years of experience". Then check every requirement you quoted is really in the posting. Only then run the QA checklist.
8. **Run the QA checklist.** Fix anything that fails.
9. **Build:** letters JSON → `node tools/build_cover_letters.js letters.json OUT` → LibreOffice PDF → check one page. **Save and attach as PDF:** build the letter (matching the resume's header), export it to **PDF**, and save `CoverLetter_<company>.pdf` in the application's CRM folder. **PDF only. Don't leave a .docx or any other copy in the folder.** For edits, rebuild from the source in the working session. Point `cover_letter_file` at the **PDF** and set `cover_letter_version` with `crm.py`. The user sends the PDF directly, so check it renders cleanly on one page.
10. **Tell the user** anything in the posting they should know for their own follow-up and outreach (hybrid or office days, travel, "contact the hiring manager" instructions, closing dates). Outreach and follow-ups are theirs. The AI doesn't do them.

## Content
- Build each letter from the user's resume, my-facts.md and the job posting only. No customer names, client stories or deal anecdotes.

## Structure
- **Header:** name, location, phone, job-search email, LinkedIn (from `config.json`). Date.
- **Greeting:** the hiring manager's name if the posting or company page names one; otherwise "Dear [Company] Hiring Team,". Never guess a name.
- **Paragraph 1:** exact job title + the one fact that best matches the role's centre of gravity.
- **Proof block:** "How my experience lines up with the role:" followed by 3–4 bullets. Each has a bold lead-in phrasing the requirement, then the specific approved fact.
- **Optional paragraph:** an honest gap statement, or the technical/builder angle when the product is technical.
- **Close:** one or two sentences. Welcome a conversation, thank them. Then "Sincerely," and their name.
- **Length:** one page, roughly 250–400 words.
- **Casual version on request:** drop the bullet block and write the same facts as short conversational paragraphs. Same facts, nothing added. The bullet format stays the default.

## Why (evidence)
- **Send a letter even when optional.** Tailored letters were linked to 53% more callbacks than none, and 87% of 236 surveyed recruiters said they read them (ResumeGo, C, vendor). WorkBC: "When in doubt, include one!" (C).
- **Polish and tailoring alone no longer stand out.** After AI writing tools spread on Freelancer.com:
  - The link between how tailored a letter was and whether it got a callback fell 51%, and the link to offers fell 79% (Cui, Dias & Ye, A).
  - Without a working signal, employers hire top-quintile workers 19% less (Galdin & Silbert, A).
  - Employers shift to hard-to-fake signals like work history.
  - **So every letter must carry specific, verifiable facts, not generic enthusiasm.**
- **Use the posting's exact words.** Greenhouse keyword filters need an exact match: "the keyword from your search must exactly match the keyword in the application" (Greenhouse docs, C).
- **One page, about three paragraphs, address by name, don't repeat the resume, active voice** (WorkBC, C).
- **Zero errors.** Fixing writing errors raised hiring 8% in a randomized experiment (van Inwegen et al., A).
- **What AE postings ask for** (primary, Dec 2026):
  - years of B2B SaaS closing (often 3–5+)
  - consistent quota achievement
  - deal size and cycle
  - buyer titles
  - tools and methods (Salesforce, HubSpot, Gong; never claim a methodology or certification the user doesn't hold)

## QA checklist (every letter)
- [ ] Every claim traces to the user's resume, my-facts.md and what they've said in chat.
- [ ] No invented scenario, anecdote, name or number.
- [ ] Mentions the exact job title and at least 3 requirements in the posting's own words.
- [ ] No generic filler ("excited to leverage my passion", "perfect fit", "dynamic", "synergy").
- [ ] Gaps handled per step 5. Nothing implied that isn't true.
- [ ] One page. Spelling and grammar clean. Spelling matches the user's country.
- [ ] Greeting is not a guessed name.
- [ ] PDF rendered and visually checked (one page). Saved to the CRM folder. `cover_letter_file` points to the PDF.

## Sources
- Galdin & Silbert (2025): https://arxiv.org/abs/2511.08785 · Tuck summary: https://tuck.dartmouth.edu/news/articles/what-happens-to-hiring-when-ai-writes-job-applications
- Cui, Dias & Ye (2025): https://arxiv.org/html/2509.25054v2
- van Inwegen, Munyikwa & Horton: https://nber.org/papers/w30886
- ResumeGo (2020): https://www.resumego.net/research/cover%20letters/
- Greenhouse Talent Filtering: https://support.greenhouse.io/hc/en-us/articles/27104809835291-Talent-Filtering
- WorkBC: https://www.workbc.ca/get-support/job-application-tips/resume-and-cover-letter
- Job Bank: https://www.jobbank.gc.ca/findajob/resources/apply-for-jobs
