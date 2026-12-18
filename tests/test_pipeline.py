import json
import unittest
from pathlib import Path

from jobscraper.dedupe import dedupe
from jobscraper.extract import parse_pay, rules_extract

ROOT = Path(__file__).resolve().parent.parent
POSTS = json.loads((ROOT / "sample_data" / "sample_posts.json").read_text(encoding="utf-8"))


class PipelineTests(unittest.TestCase):
    def test_parse_pay(self):
        self.assertEqual(parse_pay("$70-90/hr"), (70.0, 90.0, "USD", "hour"))
        self.assertEqual(parse_pay("€85k - €110k"), (85000.0, 110000.0, "EUR", "year"))
        self.assertEqual(parse_pay("no pay listed"), (None, None, "", ""))

    def test_hn_line_is_split_into_fields(self):
        job = rules_extract(POSTS[0])
        self.assertEqual(job.company, "Northwind Labs")
        self.assertEqual(job.title, "Senior Backend Engineer")
        self.assertEqual(job.remote, "remote")
        self.assertIn("FastAPI", job.skills)

    def test_onsite_detected(self):
        self.assertEqual(rules_extract(POSTS[6]).remote, "onsite")

    def test_dedupe_removes_reposts_and_cross_posts(self):
        jobs, removed = dedupe([rules_extract(p) for p in POSTS])
        self.assertEqual(removed, 2)
        self.assertEqual(len(jobs), 6)

    def test_injected_text_does_not_change_fields(self):
        job = rules_extract(POSTS[5])
        self.assertEqual(job.title, "Contract Go Developer")
        self.assertNotIn("bot", job.title)


if __name__ == "__main__":
    unittest.main()
