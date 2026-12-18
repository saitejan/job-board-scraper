"""Sources. Each yields raw posts as dicts: {source, id, url, text, hints}.

Only public, documented job APIs are used:
- Greenhouse Job Board API  (boards-api.greenhouse.io/v1/boards/<token>/jobs)
- Lever Postings API        (api.lever.co/v0/postings/<company>?mode=json)
- Hacker News "Who is hiring?" threads via the official Algolia HN API
- A local JSON file (for offline demos and tests)
Before adding any other site, read its terms and robots.txt.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Iterator

from .polite import PoliteClient

TAG_RE = re.compile(r"<[^>]+>")


def strip_html(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<\s*(br|p|li|/li|/p)\b[^>]*>", "\n", text, flags=re.I)
    text = TAG_RE.sub("", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def greenhouse(client: PoliteClient, board: str) -> Iterator[dict]:
    data = client.get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
    for job in data.get("jobs", []):
        yield {
            "source": f"greenhouse:{board}",
            "id": str(job.get("id")),
            "url": job.get("absolute_url", ""),
            "text": strip_html(job.get("content", "")),
            "hints": {
                "title": job.get("title"),
                "company": board,
                "location": (job.get("location") or {}).get("name"),
                "posted_at": job.get("updated_at"),
            },
        }


def lever(client: PoliteClient, company: str) -> Iterator[dict]:
    data = client.get_json(f"https://api.lever.co/v0/postings/{company}?mode=json")
    for job in data:
        cats = job.get("categories") or {}
        salary = job.get("salaryRange") or {}
        yield {
            "source": f"lever:{company}",
            "id": job.get("id", ""),
            "url": job.get("hostedUrl", ""),
            "text": job.get("descriptionPlain", "") or strip_html(job.get("description", "")),
            "hints": {
                "title": job.get("text"),
                "company": company,
                "location": cats.get("location"),
                "workplace": job.get("workplaceType"),
                "pay_min": salary.get("min"),
                "pay_max": salary.get("max"),
                "currency": salary.get("currency"),
                "pay_period": salary.get("interval"),
                "posted_at": job.get("createdAt"),
            },
        }


def hn_who_is_hiring(client: PoliteClient, limit: int = 200) -> Iterator[dict]:
    """Top-level comments of the newest 'Ask HN: Who is hiring?' thread."""
    search = client.get_json(
        "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=5"
    )
    story = next((h for h in search.get("hits", []) if "who is hiring" in (h.get("title") or "").lower()), None)
    if story is None:
        return
    item = client.get_json(f"https://hn.algolia.com/api/v1/items/{story['objectID']}")
    for child in (item.get("children") or [])[:limit]:
        if not child.get("text"):
            continue
        yield {
            "source": "hn:whoishiring",
            "id": str(child.get("id")),
            "url": f"https://news.ycombinator.com/item?id={child.get('id')}",
            "text": strip_html(child["text"]),
            "hints": {"posted_at": child.get("created_at")},
        }


def local_file(path: str | Path) -> Iterator[dict]:
    for post in json.loads(Path(path).read_text(encoding="utf-8")):
        post.setdefault("hints", {})
        yield post
