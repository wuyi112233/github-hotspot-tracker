import json
import os
import sys
import unittest
import urllib.error
from unittest import mock
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from github_hotspot_tracker.core import (  # noqa: E402
    HotspotError, _get_json, _retry_after_seconds, build_query, fetch_repos, parse_repos, render_csv, render_json, render_markdown)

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

    def test_build_query_min_forks(self):
        q = build_query(days=7, min_stars=50, min_forks=10,
                        today=date(2026, 12, 15))
        self.assertEqual(q, "created:>2026-12-08 stars:>=50 forks:>=10")
        # Default keeps the query unchanged (no forks qualifier)
        self.assertNotIn("forks:", build_query(today=date(2026, 12, 15)))

    def test_build_query_keyword_and_archived(self):
        q = build_query(days=7, min_stars=50, keyword="agent memory",
                        exclude_archived=True, today=date(2026, 12, 16))
        self.assertEqual(
            q, 'created:>2026-12-09 stars:>=50 archived:false "agent memory"')
        # Single-word keyword stays unquoted; defaults unchanged
        self.assertTrue(build_query(keyword="llm",
                                    today=date(2026, 12, 16)).endswith(" llm"))
        self.assertNotIn("archived:", build_query(today=date(2026, 12, 16)))

    def test_build_query_quotes_spaced_language(self):
        # "Jupyter Notebook" unquoted would leak "Notebook" as free text
        q = build_query(language="Jupyter Notebook",
                        today=date(2026, 12, 16))
        self.assertIn('language:"Jupyter Notebook"', q)
        self.assertIn("language:Python",
                      build_query(language="Python", today=date(2026, 12, 16)))

    def test_description_whitespace_collapsed(self):
        payload = {"items": [dict(SAMPLE["items"][0],
                                  description="line one\nline  two\t end")]}
        repos = parse_repos(payload)
        self.assertEqual(repos[0].description, "line one line two end")
        self.assertEqual(len(render_markdown(repos).strip().splitlines()), 5)  # title, blank, header, separator, 1 row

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
            build_query(min_forks=-1)
        with self.assertRaises(ValueError):
            fetch_repos("stars:>=1", limit=0)
        with self.assertRaises(ValueError):
            fetch_repos("stars:>=1", limit=101)
        with self.assertRaises(ValueError):
            fetch_repos("stars:>=1", sort="bogus")

    def test_retry_on_rate_limit(self):
        err = urllib.error.HTTPError(
            "https://api.github.com", 429, "rate limited",
            {"Retry-After": "1"}, None)
        ok = mock.MagicMock()
        ok.__enter__.return_value.read.return_value = b'{"items": []}'
        # json.load reads from the response object
        import io as _io
        ok.__enter__.return_value = _io.BytesIO(b'{"items": []}')
        waits = []
        with mock.patch("urllib.request.urlopen",
                        side_effect=[err, ok]):
            payload = _get_json(object(), sleep=waits.append)
        self.assertEqual(payload, {"items": []})
        self.assertEqual(waits, [1.0])  # honored Retry-After

    def test_gives_up_with_friendly_error(self):
        err = urllib.error.HTTPError(
            "https://api.github.com", 403, "forbidden", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(HotspotError) as ctx:
                _get_json(object(), retries=1, sleep=lambda _: None)
        self.assertIn("GITHUB_TOKEN", str(ctx.exception))

    def test_build_query_license_and_forks(self):
        q = build_query(days=14, min_stars=50, license="MIT",
                        exclude_forks=True, today=date(2026, 12, 17))
        self.assertEqual(
            q, "created:>2026-12-03 stars:>=50 license:mit fork:false")
        # Defaults keep the query unchanged
        q0 = build_query(today=date(2026, 12, 17))
        self.assertNotIn("license:", q0)
        self.assertNotIn("fork:", q0)
        with self.assertRaises(ValueError):
            build_query(license="mit license")
        with self.assertRaises(ValueError):
            build_query(license='mit" OR stars:>0')

    def test_csv_formula_injection_neutralized(self):
        repos = parse_repos(SAMPLE)
        repos[0].description = "=HYPERLINK(\"https://evil.example\")"
        out = render_csv(repos)
        self.assertIn("'=HYPERLINK", out)
        repos[0].description = "  @SUM(1+1)"
        self.assertIn("'  @SUM", render_csv(repos))
        repos[0].description = "Normal description"
        self.assertIn("Normal description", render_csv(repos))
        self.assertNotIn("'Normal", render_csv(repos))

    def test_build_query_owner(self):
        q = build_query(days=14, min_stars=50, owner="openai",
                        today=date(2026, 12, 18))
        self.assertEqual(q, "created:>2026-12-04 stars:>=50 user:openai")
        self.assertNotIn("user:", build_query(today=date(2026, 12, 18)))
        for bad in ("-openai", "openai-", "open ai", 'x" OR stars:>0', "a" * 40):
            with self.assertRaises(ValueError):
                build_query(owner=bad)

    def test_cli_output_error_is_friendly(self):
        from github_hotspot_tracker import cli
        with mock.patch.object(cli, "fetch_repos", return_value=[]), \
                mock.patch("sys.stderr") as err:
            rc = cli.main(["--output", "/no-such-dir-xyz/out.md"])
        self.assertEqual(rc, 1)
        self.assertIn("cannot write", "".join(
            str(c) for c in err.write.call_args_list))

    def test_build_query_active_days(self):
        q = build_query(days=30, min_stars=50, active_days=7,
                        today=date(2026, 12, 19))
        self.assertEqual(
            q, "created:>2026-11-19 stars:>=50 pushed:>2026-12-12")
        self.assertNotIn("pushed:", build_query(today=date(2026, 12, 19)))
        with self.assertRaises(ValueError):
            build_query(active_days=-1)

    def test_keyword_cannot_inject_qualifiers(self):
        # Unquoted, these would act as search syntax, not search text
        self.assertTrue(build_query(
            keyword="stars:>0", today=date(2026, 12, 19)
        ).endswith(' "stars:>0"'))
        self.assertTrue(build_query(
            keyword="-spam", today=date(2026, 12, 19)
        ).endswith(' "-spam"'))
        self.assertTrue(build_query(
            keyword="llm", today=date(2026, 12, 19)).endswith(" llm"))

    def test_fetch_order(self):
        from github_hotspot_tracker import core
        seen = {}

        def fake_get_json(request):
            seen["url"] = request.full_url
            return {"items": []}

        with mock.patch.object(core, "_get_json", fake_get_json):
            fetch_repos("stars:>=50", order="asc")
        self.assertIn("order=asc", seen["url"])
        with mock.patch.object(core, "_get_json", fake_get_json):
            fetch_repos("stars:>=50")  # default stays desc
        self.assertIn("order=desc", seen["url"])
        with self.assertRaises(ValueError):
            fetch_repos("stars:>=50", order="sideways")

    def test_markdown_escapes_pipes_in_name_and_language(self):
        repos = parse_repos(SAMPLE)
        repos[0].full_name = "octo/a|b"
        repos[0].language = "C|C++"
        md = render_markdown(repos)
        self.assertIn("[octo/a\\|b]", md)
        self.assertIn("C\\|C++", md)
        # Still exactly 6 columns (7 unescaped pipes) in the data row
        row = md.strip().splitlines()[-1]
        self.assertEqual(row.replace("\\|", "").count("|"), 7)

    def test_build_query_max_stars(self):
        q = build_query(days=7, min_stars=50, max_stars=500,
                        today=date(2026, 12, 21))
        self.assertEqual(
            q, "created:>2026-12-14 stars:>=50 stars:<=500")
        # Default (0) keeps the query unchanged: no upper bound
        self.assertNotIn("stars:<=", build_query(today=date(2026, 12, 21)))
        with self.assertRaises(ValueError):
            build_query(max_stars=-1)
        with self.assertRaises(ValueError):
            build_query(min_stars=100, max_stars=50)

    def test_retry_after_fractional_seconds(self):
        # "0.5" is a valid Retry-After; it used to be ignored (isdigit
        # check) and the full 2s backoff was waited instead.
        err = urllib.error.HTTPError(
            "https://api.github.com", 429, "rate limited",
            {"Retry-After": "0.5"}, None)
        ok = mock.MagicMock()
        import io as _io
        ok.__enter__.return_value = _io.BytesIO(b'{"items": []}')
        waits = []
        with mock.patch("urllib.request.urlopen", side_effect=[err, ok]):
            payload = _get_json(object(), sleep=waits.append)
        self.assertEqual(payload, {"items": []})
        self.assertEqual(waits, [0.5])

    def test_build_query_max_forks(self):
        q = build_query(days=7, min_stars=50, min_forks=5, max_forks=100,
                        today=date(2026, 12, 22))
        self.assertEqual(
            q, "created:>2026-12-15 stars:>=50 forks:>=5 forks:<=100")
        self.assertNotIn("forks:<=", build_query(today=date(2026, 12, 22)))
        with self.assertRaises(ValueError):
            build_query(max_forks=-1)
        with self.assertRaises(ValueError):
            build_query(min_forks=10, max_forks=5)

    def test_retry_after_http_date(self):
        # HTTP-date form names an absolute retry time; it used to be
        # ignored in favor of the full backoff.
        from datetime import datetime, timedelta, timezone
        import email.utils
        soon = datetime.now(timezone.utc) + timedelta(seconds=30)
        wait = _retry_after_seconds(email.utils.format_datetime(soon), 2.0)
        self.assertTrue(25 < wait <= 30, wait)
        past = datetime.now(timezone.utc) - timedelta(seconds=30)
        self.assertEqual(
            _retry_after_seconds(email.utils.format_datetime(past), 2.0), 0.0)
        self.assertEqual(_retry_after_seconds("not-a-date", 2.0), 2.0)
        self.assertEqual(_retry_after_seconds(None, 2.0), 2.0)


    def test_build_query_exclude_topic(self):
        q = build_query(days=7, min_stars=50, topic="ai",
                        exclude_topic="Awesome-List",
                        today=date(2026, 12, 23))
        self.assertEqual(
            q, "created:>2026-12-16 stars:>=50 topic:ai "
               "-topic:awesome-list")
        self.assertNotIn("-topic:", build_query(today=date(2026, 12, 23)))
        for bad in ("awesome list", "-ai", 'x" OR stars:>0', "a" * 51):
            with self.assertRaises(ValueError):
                build_query(exclude_topic=bad)
        with self.assertRaises(ValueError):
            build_query(topic="ai", exclude_topic="AI")

    def test_markdown_link_brackets_and_url_parens(self):
        repos = parse_repos(SAMPLE)
        repos[0].full_name = "octo/a[b]"
        repos[0].html_url = "https://github.com/octo/a(b) c"
        md = render_markdown(repos)
        self.assertIn(r"[octo/a\[b\]](https://github.com/octo/a%28b%29%20c)", md)

    def test_build_query_exclude_owner(self):
        q = build_query(days=7, min_stars=50, owner="openai",
                        exclude_owner="some-bot",
                        today=date(2026, 12, 24))
        self.assertEqual(
            q, "created:>2026-12-17 stars:>=50 user:openai -user:some-bot")
        self.assertNotIn("-user:", build_query(today=date(2026, 12, 24)))
        for bad in ("-bot", "bot-", "some bot", 'x" OR stars:>0', "a" * 40):
            with self.assertRaises(ValueError):
                build_query(exclude_owner=bad)
        with self.assertRaises(ValueError):
            build_query(owner="OpenAI", exclude_owner="openai")

    def test_keyword_boolean_operators_quoted(self):
        # A bare AND/OR/NOT or parentheses are GitHub boolean syntax,
        # not search text, unless quoted.
        for kw in ("OR", "and", "NOT", "(agent)"):
            self.assertTrue(build_query(
                keyword=kw, today=date(2026, 12, 24)
            ).endswith(f' "{kw}"'), kw)
        self.assertTrue(build_query(
            keyword="android", today=date(2026, 12, 24)
        ).endswith(" android"))

    def test_build_query_exclude_language(self):
        q = build_query(days=7, min_stars=50, language="Go",
                        exclude_language="Jupyter Notebook",
                        today=date(2026, 12, 25))
        self.assertEqual(
            q, 'created:>2026-12-18 stars:>=50 language:Go '
               '-language:"Jupyter Notebook"')
        self.assertNotIn("-language:",
                         build_query(today=date(2026, 12, 25)))
        with self.assertRaises(ValueError):
            build_query(language="Python", exclude_language="python")

    def test_parse_repos_malformed_topics_and_counts(self):
        repos = parse_repos({"items": [{
            "full_name": "octo/x", "html_url": "https://example.com/x",
            "description": "d", "stargazers_count": "many",
            "forks_count": None, "language": "Python",
            "created_at": "2026-12-25T00:00:00Z", "topics": "ai"}]})
        self.assertEqual(repos[0].topics, ["ai"])
        self.assertEqual((repos[0].stars, repos[0].forks), (0, 0))

    def test_build_query_exclude_license(self):
        q = build_query(days=7, min_stars=50, license="mit",
                        exclude_license="GPL-3.0",
                        today=date(2026, 12, 26))
        self.assertEqual(
            q, "created:>2026-12-19 stars:>=50 license:mit "
               "-license:gpl-3.0")
        self.assertNotIn("-license:",
                         build_query(today=date(2026, 12, 26)))
        for bad in ("-mit", "mit license", 'x" OR stars:>0'):
            with self.assertRaises(ValueError):
                build_query(exclude_license=bad)
        with self.assertRaises(ValueError):
            build_query(license="MIT", exclude_license="mit")

    def test_invalid_json_and_reset_are_friendly_errors(self):
        import io as _io

        class Resp(_io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        # Non-JSON body: retried, then HotspotError, not JSONDecodeError
        waits = []
        with mock.patch("urllib.request.urlopen",
                        return_value=Resp(b"not json")):
            with self.assertRaises(HotspotError):
                _get_json(object(), retries=1, sleep=waits.append)
        self.assertEqual(waits, [2.0])
        # Connection reset mid-request: same treatment, no traceback
        with mock.patch("urllib.request.urlopen",
                        side_effect=ConnectionResetError("reset")):
            with self.assertRaises(HotspotError):
                _get_json(object(), retries=0, sleep=lambda _: None)
        # A reset followed by a good response recovers
        ok = Resp(json.dumps(SAMPLE).encode())
        with mock.patch("urllib.request.urlopen",
                        side_effect=[ConnectionResetError("reset"), ok]):
            payload = _get_json(object(), sleep=lambda _: None)
        self.assertEqual(payload["items"][0]["full_name"], "octo/example")

    def test_build_query_exclude_keyword(self):
        q = build_query(days=7, min_stars=50, keyword="agent",
                        exclude_keyword="tutorial",
                        today=date(2026, 12, 27))
        self.assertEqual(
            q, "created:>2026-12-20 stars:>=50 agent -tutorial")
        # Phrases / syntax-like values stay quoted after the minus
        self.assertTrue(build_query(
            exclude_keyword="getting started",
            today=date(2026, 12, 27)).endswith(' -"getting started"'))
        self.assertTrue(build_query(
            exclude_keyword="stars:>0",
            today=date(2026, 12, 27)).endswith(' -"stars:>0"'))
        self.assertNotIn("-tutorial",
                         build_query(today=date(2026, 12, 27)))
        with self.assertRaises(ValueError):
            build_query(keyword="Agent", exclude_keyword="agent")

    def test_parse_repos_non_string_fields(self):
        # Null/number text fields used to crash .split() or rendering;
        # a non-list items / non-dict item crashed iteration too.
        repos = parse_repos({"items": [
            {"full_name": None, "html_url": 42, "description": 123,
             "stargazers_count": 5, "forks_count": 1, "language": None,
             "created_at": None, "topics": {"ai": True}},
            "not-a-dict",
        ]})
        self.assertEqual(len(repos), 1)
        self.assertEqual(repos[0].full_name, "")
        self.assertEqual(repos[0].description, "123")
        self.assertEqual(repos[0].language, "-")
        self.assertEqual(repos[0].topics, [])
        self.assertIn("123", render_markdown(repos))
        self.assertEqual(parse_repos({"items": {"a": 1}}), [])
        self.assertEqual(parse_repos([]), [])

    def test_build_query_good_first_issues(self):
        q = build_query(days=7, min_stars=50, good_first_issues=3,
                        today=date(2026, 12, 28))
        self.assertEqual(
            q, "created:>2026-12-21 stars:>=50 good-first-issues:>=3")
        self.assertNotIn("good-first-issues:",
                         build_query(today=date(2026, 12, 28)))
        with self.assertRaises(ValueError):
            build_query(good_first_issues=-1)

    def test_markdown_newlines_in_name_and_language(self):
        # A newline in the name/language used to split the table row
        # across lines; a newline in the URL broke the link too.
        repos = parse_repos(SAMPLE)
        repos[0].full_name = "octo/a\nb"
        repos[0].language = "Py\nthon"
        repos[0].html_url = "https://github.com/octo/a\nb"
        md = render_markdown(repos)
        self.assertEqual(len(md.strip().splitlines()), 5)
        self.assertIn("[octo/a b](https://github.com/octo/a%0Ab)", md)
        self.assertIn("Py thon", md)

    def test_build_query_help_wanted_issues(self):
        q = build_query(days=7, min_stars=50, help_wanted_issues=2,
                        today=date(2026, 12, 29))
        self.assertEqual(
            q, "created:>2026-12-22 stars:>=50 help-wanted-issues:>=2")
        self.assertNotIn("help-wanted-issues:",
                         build_query(today=date(2026, 12, 29)))
        with self.assertRaises(ValueError):
            build_query(help_wanted_issues=-1)

    def test_markdown_created_cell_and_url_pipe_escaped(self):
        # The Created cell was left unescaped: a pipe/newline in it
        # split the row, and a pipe in the URL added a table column.
        repos = parse_repos(SAMPLE)
        repos[0].created_at = "2026-12-01|evil\nnext"
        repos[0].html_url = "https://github.com/octo/a|b"
        md = render_markdown(repos)
        self.assertEqual(len(md.strip().splitlines()), 5)
        self.assertIn("2026-12-01\\|evil next", md)
        self.assertIn("(https://github.com/octo/a%7Cb)", md)

    def test_build_query_size_range(self):
        q = build_query(days=7, min_stars=50, min_size_kb=100,
                        max_size_kb=10240, today=date(2026, 12, 30))
        self.assertEqual(
            q, "created:>2026-12-23 stars:>=50 size:>=100 size:<=10240")
        self.assertNotIn("size:", build_query(today=date(2026, 12, 30)))
        with self.assertRaises(ValueError):
            build_query(min_size_kb=-1)
        with self.assertRaises(ValueError):
            build_query(min_size_kb=100, max_size_kb=50)

    def test_huge_window_is_friendly_error(self):
        # --days 1000000000 used to escape as a raw OverflowError
        # traceback from timedelta instead of a validation error.
        with self.assertRaises(ValueError):
            build_query(days=1000000000)
        with self.assertRaises(ValueError):
            build_query(active_days=1000000000)

    def test_build_query_min_topics(self):
        q = build_query(days=7, min_stars=50, min_topics=3,
                        today=date(2026, 12, 31))
        self.assertEqual(
            q, "created:>2026-12-24 stars:>=50 topics:>=3")
        self.assertNotIn("topics:", build_query(today=date(2026, 12, 31)))
        with self.assertRaises(ValueError):
            build_query(min_topics=-1)

    def test_csv_url_and_created_formula_injection_neutralized(self):
        # The url/created cells used to skip the _csv_safe guard.
        repos = parse_repos(SAMPLE)
        repos[0].html_url = "=HYPERLINK(evil)"
        repos[0].created_at = "@SUM(1+1)"
        out = render_csv(repos)
        self.assertIn("'=HYPERLINK(evil)", out)
        self.assertIn("'@SUM(1+1)", out)
        self.assertNotIn(",=HYPERLINK", out)

    def test_build_query_max_topics(self):
        q = build_query(days=7, min_stars=50, min_topics=2,
                        max_topics=10, today=date(2027, 1, 1))
        self.assertEqual(
            q, "created:>2026-12-25 stars:>=50 topics:>=2 topics:<=10")
        self.assertNotIn("topics:<=", build_query(today=date(2027, 1, 1)))
        with self.assertRaises(ValueError):
            build_query(max_topics=-1)
        with self.assertRaises(ValueError):
            build_query(min_topics=5, max_topics=3)

    def test_topic_slug_validated(self):
        # --topic used to accept spaces/colons and build a query that
        # silently matched nothing, unlike --exclude-topic.
        q = build_query(topic=" Machine-Learning ",
                        today=date(2027, 1, 1))
        self.assertIn("topic:machine-learning", q)
        for bad in ("machine learning", "ai:evil", "-ai", "ai_agent"):
            with self.assertRaises(ValueError):
                build_query(topic=bad)

    def test_build_query_min_issues(self):
        q = build_query(days=7, min_stars=50, min_issues=5,
                        today=date(2027, 1, 2))
        self.assertEqual(
            q, "created:>2026-12-26 stars:>=50 issues:>=5")
        self.assertNotIn("issues:>=",
                         build_query(today=date(2027, 1, 2)))
        with self.assertRaises(ValueError):
            build_query(min_issues=-1)

    def test_language_name_validated(self):
        # --language / --exclude-language used to pass a colon
        # through as extra search syntax instead of a language name.
        for good in ("Python", "C++", "C#", "Jupyter Notebook"):
            self.assertIn("language:", build_query(
                language=good, today=date(2027, 1, 2)))
        for bad in ("python:stars:>0", "-python", "py/thons"):
            with self.assertRaises(ValueError):
                build_query(language=bad)
            with self.assertRaises(ValueError):
                build_query(exclude_language=bad)

    def test_empty(self):
        self.assertIn("No repositories", render_markdown([]))


if __name__ == "__main__":
    unittest.main()
