import json
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from github_hotspot_tracker.core import (  # noqa: E402
    build_query, fetch_repos, parse_repos, render_csv, render_json, render_markdown)

SAMPLE = {"items": [{
    "full_name": "octo/example", "html_url": "https://github.com/octo/example",
    "description": "A | pipe", "stargazers_count": 123, "forks_count": 4,
    "language": "Python", "created_at": "2026-12-10T00:00:00Z",
    "topics": ["ai"]}]}


class TestCore(unittest.TestCase):
    def test_build_query(self):
        q = build_query(days=7, min_stars=50, language="Python",
                        topic="ai", today=date(2026, 12, 15))
        self.assertEqual(
            q, "created:>2026-12-08 stars:>=50 language:Python topic:ai")

    def test_parse_and_render(self):
        repos = parse_repos(SAMPLE)
        self.assertEqual(repos[0].stars, 123)
        self.assertEqual(repos[0].created_at, "2026-12-10")
        md = render_markdown(repos)
        self.assertIn("[octo/example](https://github.com/octo/example)", md)
        self.assertIn("A \\| pipe", md)
        self.assertEqual(json.loads(render_json(repos))[0]["forks"], 4)

    def test_render_csv(self):
        repos = parse_repos(SAMPLE)
        repos[0].description = "Fast, rising"
        rows = render_csv(repos).strip().splitlines()
        self.assertEqual(rows[0].split(",")[0], "repository")
        self.assertIn("octo/example", rows[1])
        self.assertIn('"Fast, rising"', rows[1])  # comma fields are quoted
        self.assertIn("ai", rows[1])

    def test_validation(self):
        with self.assertRaises(ValueError):
            build_query(days=0)
        with self.assertRaises(ValueError):
            build_query(min_stars=-1)
        with self.assertRaises(ValueError):
            fetch_repos("stars:>=1", limit=0)
        with self.assertRaises(ValueError):
            fetch_repos("stars:>=1", limit=101)
        with self.assertRaises(ValueError):
            fetch_repos("stars:>=1", sort="bogus")

    def test_empty(self):
        self.assertIn("No repositories", render_markdown([]))


if __name__ == "__main__":
    unittest.main()
