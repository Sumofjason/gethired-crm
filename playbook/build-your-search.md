# Build the user's search (for the AI assistant)

The search starts blank on purpose. Every user gets a search built from **their** resume, location and the way they want to work. Do this during setup, and again whenever the user wants to change direction. Never copy anyone else's settings.

## 1. Read the resume
- List the roles their experience genuinely fits, by the titles employers actually use (look at a few real postings to check the wording).
- Include **stepping-stone roles**: a role one level down, or a nearby role, that gets them into a company or a new field (for example a sales rep applying for SDR/BDR roles). Ask before adding these.
- Note anything that rules a role out: a required licence, degree, language or skill they don't have. Don't decide for them; ask.

## 2. Ask about place and work setup
Ask, one at a time:
1. **Where do you live?** (city, region, country)
2. **Which work setups do you want?** Remote, hybrid, in-office, or a mix.
3. **For hybrid or in-office, how far will you commute?** For example "up to 50 km" or "45 minutes".
4. **For remote roles, where are you allowed to work from?** Usually their country; some remote jobs only hire in certain regions or time zones.
5. **How much travel is acceptable?** For example "none", "occasional", "up to 25%".
6. **Anything else that rules a job out?** For example a language requirement they don't meet, commission-only pay, night shifts, or a minimum salary.

## 3. Turn the answers into settings (`feed/search.json`)
- `titles`: the titles from step 1, in plain words, for example `["account executive", "account manager", "sales development representative"]`.
- `titles_exclude`: words that rule a title out, for example seniority they don't want (`"director"`, `"vp"`) or other fields that share a word (`"engineer"`, `"intern"`).
- `country` / `country_name`: their country as a two-letter code and in words, for example `"CA"` / `"Canada"`.
- `places`: every place name that counts as "in their area":
  - for remote roles, the country name (and region names if remote jobs there are limited to regions);
  - for hybrid or in-office roles, **every city and town within their commute**. Work this out from the distance they gave you: list the cities, show the list to them, and add or remove places they mention. The feed can't measure distance itself, so this list is how commute distance is applied.
- `work_setup`: any of `"remote"`, `"hybrid"`, `"onsite"`.
- `commute`, `travel`: their answers in plain words, for your own judging of each posting.
- `exclude_if_posting_mentions`: phrases from step 2.6 that drop a job automatically, for example `"fluent french required"`. Keep this short; you judge the rest when you read each posting.
- `max_age_days`: how old a posting can be (14 is a good default).

## 4. Build the company list (`feed/companies.json`)
- Suggest companies in their field and area that hire for their titles. For each, find its job board (Greenhouse, Lever, Ashby, BambooHR, Workday or UltiPro) and add `{"name": "...", "ats": "...", "slug": "..."}`. `python3 feed/recon_detect.py` can find boards for companies added to Recon.
- Start small (10 to 30 companies) and grow it as the search goes. Ask before adding companies the user hasn't heard of.

## 5. Write it into their profile and show them
- Copy the decisions into `my-profile.md` (what they're looking for and their drop rules), with the date.
- Show the user the final titles, places, work setup and companies before the first search. Change anything they correct.
- Run `python3 feed/jobfeed.py --only boards` first (free) and check the results look right before using any paid API.

## When to revisit
- The user changes direction, moves, or changes their mind about remote/hybrid/office.
- Their passes keep giving the same reason (see the "Why you pass" table on the Scorecard): add it to the settings.
- A search keeps returning nothing: widen titles or places, and say what you changed.
