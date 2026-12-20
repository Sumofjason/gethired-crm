# Applying to approved jobs (for the AI assistant)

## What to expect (say this to the user)
Most application sites can't be completed by the AI: they need an account, a CAPTCHA, or answers only the user can give. Those jobs go straight to **My to-do** with the cover letter ready. The AI is most useful when a posting gives a real person's email (a hiring manager or recruiter, not a no-reply address): draft the application email with the resume and cover letter attached and show it to the user to review and send. Never send it without their OK.

Only for jobs the user moved to **Approved** ("AI is applying" column), and only if the user has said the AI may fill application forms.

- Check the posting is still live first (`python3 crm.py verify-postings`).
- For written questions, start from the saved answer in `answer-bank.md` and tailor it to this job. New questions: draft an answer from the resume and `my-facts.md`, show it, and once approved add it to the answer bank with the date.
- Fill the form in the built-in browser using the job-search email, the base resume in `library/resumes/`, and the job's cover letter PDF. Answers come only from the resume, `my-facts.md` and what the user has said.
- Stop before Submit and show the user every answer, until they say otherwise.
- Never type passwords, create accounts, solve CAPTCHAs, or answer voluntary self-identification, disability or demographic questions. Hand those to the user.
- Anything blocked (sign-in, CAPTCHA, a question whose true answer isn't known, LinkedIn-only apply): `python3 crm.py set <id> status=Manual manual_reason="<what blocked it>"`. It appears in **My to-do**.
- After a submit: `python3 crm.py set <id> status=Applied apply_email=jobsearch` and log it with `python3 crm.py log <id> applied "Submitted via <site>"`.
