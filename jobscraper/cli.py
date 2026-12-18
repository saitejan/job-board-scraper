"""Command line entry point: python -m jobscraper --config config.json"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter

from . import sources
from .dedupe import dedupe
from .export import to_csv, to_sqlite
from .extract import claude_extract, rules_extract
from .polite import USER_AGENT, PoliteClient, RobotsDisallowed


def collect(config: dict, client: PoliteClient):
    for src in config.get("sources", []):
        kind = src["type"]
        try:
            if kind == "greenhouse":
                yield from sources.greenhouse(client, src["board"])
            elif kind == "lever":
                yield from sources.lever(client, src["company"])
            elif kind == "hn":
                yield from sources.hn_who_is_hiring(client, src.get("limit", 200))
            elif kind == "file":
                yield from sources.local_file(src["path"])
            else:
                print(f"  skipped unknown source type: {kind}", file=sys.stderr)
        except RobotsDisallowed as err:
            print(f"  skipped (robots.txt does not allow it): {err}", file=sys.stderr)
        except Exception as err:  # one broken source should not stop the run
            print(f"  skipped {kind}: {err}", file=sys.stderr)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Collect job posts, normalise them, remove duplicates, export.")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--csv", default="out/jobs.csv")
    ap.add_argument("--db", default="out/jobs.sqlite", help="SQLite file that keeps history across runs ('' to skip)")
    ap.add_argument("--llm", action="store_true", help="use Claude for field extraction instead of the rules")
    ap.add_argument("--keyword", action="append", default=[], help="keep only posts mentioning this (repeatable)")
    args = ap.parse_args(argv)

    config = json.load(open(args.config, encoding="utf-8"))
    contact = os.environ.get("JOBSCRAPER_CONTACT")
    client = PoliteClient(user_agent=USER_AGENT.replace("set JOBSCRAPER_CONTACT", contact) if contact else USER_AGENT,
                          delay=float(config.get("delay_seconds", 2.0)))

    extract = rules_extract
    if args.llm:
        claude = __import__("anthropic").Anthropic()
        extract = lambda post: claude_extract(post, claude)  # noqa: E731

    print("Collecting...")
    raw = list(collect(config, client))
    if args.keyword:
        kws = [k.lower() for k in args.keyword]
        raw = [p for p in raw if any(k in (p.get("text", "") + json.dumps(p.get("hints"))).lower() for k in kws)]
    n_sources = len(config.get("sources", []))
    print(f"  {len(raw)} posts from {n_sources} source{'' if n_sources == 1 else 's'}")

    print("Extracting fields with " + ("Claude" if args.llm else "rules") + "...")
    jobs = [extract(p) for p in raw]

    jobs, removed = dedupe(jobs)
    print(f"  removed {removed} duplicates, {len(jobs)} unique jobs")

    print(f"Writing {to_csv(jobs, args.csv)}")
    if args.db:
        new, updated = to_sqlite(jobs, args.db)
        print(f"Database {args.db}: {new} new, {updated} already seen")

    remote = Counter(j.remote for j in jobs)
    with_pay = sum(1 for j in jobs if j.pay_min)
    print(f"\nSummary: {remote.get('remote', 0)} remote, {remote.get('hybrid', 0)} hybrid, "
          f"{remote.get('onsite', 0)} onsite, {remote.get('unknown', 0)} unknown; {with_pay} list pay")
    for skill, n in Counter(s for j in jobs for s in j.skills).most_common(5):
        print(f"  {skill}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
