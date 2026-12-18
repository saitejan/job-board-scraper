"""Tests for the Claude extractor with a fake client, so they need no API key or network."""
import importlib.util
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from jobscraper.extract import claude_extract

ROOT = Path(__file__).resolve().parent.parent
POSTS = json.loads((ROOT / "sample_data" / "sample_posts.json").read_text(encoding="utf-8"))
HAS_SDK = importlib.util.find_spec("anthropic") and importlib.util.find_spec("pydantic")


class FakeMessages:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return self.reply(kwargs["output_format"])


def fake_client(reply):
    messages = FakeMessages(reply)
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


@unittest.skipUnless(HAS_SDK, "pip install -r requirements.txt to run the Claude extractor tests")
class ClaudeExtractTests(unittest.TestCase):
    def test_fields_come_from_the_structured_output(self):
        def reply(schema):
            return SimpleNamespace(stop_reason="end_turn", parsed_output=schema(
                title="Platform Engineer", company="Example Co", location="Berlin", remote="anywhere",
                pay_min=70000, pay_max=90000, currency="EUR", pay_period="year", skills=["Go", "Kubernetes"]))

        client, messages = fake_client(reply)
        job = claude_extract(POSTS[0], client=client)
        self.assertEqual(job.title, "Platform Engineer")
        self.assertEqual(job.pay_min, 70000)
        # Anything outside the four allowed values becomes "unknown".
        self.assertEqual(job.remote, "unknown")
        # The post goes inside <post> tags and the system prompt says to treat it as data.
        call = messages.calls[0]
        self.assertIn("<post>", call["messages"][0]["content"])
        self.assertIn("untrusted", call["system"])

    def test_refusal_falls_back_to_rules(self):
        client, _ = fake_client(lambda schema: SimpleNamespace(stop_reason="refusal", parsed_output=None))
        job = claude_extract(POSTS[0], client=client)
        self.assertEqual(job.company, "Northwind Labs")  # what the rules extractor finds


if __name__ == "__main__":
    unittest.main()
