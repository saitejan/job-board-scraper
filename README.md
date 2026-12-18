# Job board scraper

[![tests](https://github.com/saitejan/job-board-scraper/actions/workflows/tests.yml/badge.svg)](https://github.com/saitejan/job-board-scraper/actions/workflows/tests.yml)

Collects job posts from public job APIs, turns each post into clean fields, removes duplicates, and saves the result to CSV and a SQLite database that keeps history between runs.

![A run on the sample posts, then the resulting table](docs/screenshot.png)

Fields: title, company, location, remote (remote / hybrid / onsite / unknown), pay range with currency and period, skills, link, source and posting date.

## Quick start (no setup, offline)

```bash
python3 -m jobscraper --config config.sample.json
```

This reads 8 made-up sample posts in `sample_data/sample_posts.json` (fictional companies, example.com links) and writes `out/jobs.csv` and `out/jobs.sqlite`. Two of the posts are duplicates (a repost and a cross-post), so you get 6 jobs.

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

The Claude extractor's tests use a fake client, so they need no API key. They run once `anthropic` and `pydantic` are installed (`pip install -r requirements.txt`) and are skipped otherwise.

## Live sources

Copy `config.example.json` to `config.json` and fill in the boards you want:

| Type | What it reads | Config |
|---|---|---|
| `greenhouse` | Greenhouse's public Job Board API for one company | `"board": "<board token>"` |
| `lever` | Lever's public Postings API for one company | `"company": "<company slug>"` |
| `hn` | Top-level comments in the newest Hacker News "Who is hiring?" thread, through the official Algolia HN API | `"limit": 200` |
| `file` | A local JSON file of posts | `"path": "..."` |

```bash
export JOBSCRAPER_CONTACT="you@example.com"   # put in the User-Agent so site owners can reach you
python3 -m jobscraper --config config.json --keyword python --keyword remote
```

### Being a good citizen

- Every request checks the site's `robots.txt` first and skips anything it disallows (a 401/403 on robots.txt counts as "stay out").
- Requests to the same host are spaced out (`delay_seconds`, default 2).
- The User-Agent names the tool and a contact address.
- Only public, documented job APIs are built in. Before adding a new board, read its terms of service: many job sites (LinkedIn, Indeed, Glassdoor and others) forbid scraping even where robots.txt is silent. Prefer an official API or feed.

## Field extraction

- **Rules (default):** regex and keyword rules. Free, offline and fast. Handles the common `Company | Role | Location | Remote | Pay` format and the structured fields that Greenhouse and Lever already return.
- **Claude (`--llm`):** sends each post to Claude (`claude-opus-5-5`, low effort, structured output) and gets the same fields back, validated against a schema. Better on free-form posts. Falls back to the rules if Claude declines a post.

```bash
pip install -r requirements.txt
ant auth login        # or set ANTHROPIC_API_KEY
python3 -m jobscraper --config config.json --llm
```

Scraped text is untrusted, so the prompt tells Claude to treat anything in a post that looks like an instruction as part of the post. The sample data includes one post with planted instructions to show this.

## Duplicates

Two posts are the same job when they share a link, or when the company matches, the titles are at least 88% similar and the locations overlap. The more complete copy is kept.

## Running on a schedule

The SQLite database keeps `first_seen` and `last_seen` for each job, so repeated runs show what is new.

```cron
# every day at 07:30
30 7 * * * cd /path/to/job-board-scraper-demo && python3 -m jobscraper --config config.json >> out/run.log 2>&1
```

To send results to Google Sheets, import `out/jobs.csv`, or add a small exporter with the Sheets API (needs a service account).

## Layout

```
jobscraper/
  polite.py    robots.txt check, rate limit, User-Agent
  sources.py   Greenhouse, Lever, HN, local file
  extract.py   rules extractor and Claude extractor
  dedupe.py    duplicate removal
  export.py    CSV and SQLite
  cli.py       command line
sample_data/   made-up posts for the offline demo
tests/         unit tests
```

## License

MIT
