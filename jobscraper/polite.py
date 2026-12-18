"""Polite HTTP: robots.txt check, a fixed delay between requests, a clear User-Agent."""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
import urllib.robotparser

USER_AGENT = "jobscraper-demo/0.1 (+contact: set JOBSCRAPER_CONTACT)"
DEFAULT_DELAY_SECONDS = 2.0


class RobotsDisallowed(Exception):
    """Raised when a site's robots.txt does not allow the URL."""


class PoliteClient:
    def __init__(self, user_agent: str = USER_AGENT, delay: float = DEFAULT_DELAY_SECONDS, timeout: float = 20.0):
        self.user_agent = user_agent
        self.delay = delay
        self.timeout = timeout
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last_request_at: dict[str, float] = {}

    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser:
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(origin + "/robots.txt")
            try:
                req = urllib.request.Request(origin + "/robots.txt", headers={"User-Agent": self.user_agent})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    rp.parse(resp.read().decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as err:
                # 404 means no robots.txt, which allows everything. 401/403 means stay out.
                rp.parse([] if err.code == 404 else ["User-agent: *", "Disallow: /"])
            self._robots[origin] = rp
        return self._robots[origin]

    def allowed(self, url: str) -> bool:
        return self._robots_for(url).can_fetch(self.user_agent, url)

    def get_json(self, url: str):
        if not self.allowed(url):
            raise RobotsDisallowed(url)
        host = urllib.parse.urlsplit(url).netloc
        wait = self.delay - (time.monotonic() - self._last_request_at.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        finally:
            self._last_request_at[host] = time.monotonic()
