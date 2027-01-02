"""Core logic: query the public GitHub Search API and render a brief.

Standard library only. No account or token is required; an optional
GITHUB_TOKEN environment variable raises the API rate limit.
"""

from __future__ import annotations

import csv
import email.utils
import http.client
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

API_URL = "https://api.github.com/search/repositories"


@dataclass
class Repo:
    full_name: str
    html_url: str
    description: str
    stars: int
    forks: int
    language: str
    created_at: str
    topics: list


def _qualifier(name: str, value: str) -> str:
    """Render a search qualifier, quoting values GitHub would split.

    Language names such as "Jupyter Notebook" contain spaces; unquoted,
    GitHub parses the second word as a free-text term and silently
    returns wrong results. Embedded quotes are stripped.
    """
    value = value.strip().replace('"', "")
    if any(ch.isspace() for ch in value):
        return f'{name}:"{value}"'
    return f"{name}:{value}"


def _keyword_term(keyword: str) -> str:
    """Render a free-text keyword, quoting syntax-like values.

    Quote phrases, and anything GitHub would parse as syntax instead
    of text: "stars:>0" would inject a qualifier, "-foo" would
    exclude matches, and a bare AND/OR/NOT or parentheses would
    act as boolean grouping rather than search text.
    """
    if (" " in keyword or ":" in keyword or keyword.startswith("-")
            or keyword.upper() in ("AND", "OR", "NOT")
            or any(ch in keyword for ch in "()")):
        return f'"{keyword}"'
    return keyword


def build_query(days: int = 7, min_stars: int = 50, language: str = "",
                topic: str = "", min_forks: int = 0, keyword: str = "",
                max_stars: int = 0, max_forks: int = 0,
                exclude_archived: bool = False, license: str = "",
                exclude_forks: bool = False, owner: str = "",
                active_days: int = 0, exclude_topic: str = "",
                exclude_owner: str = "", exclude_language: str = "",
                exclude_license: str = "", exclude_keyword: str = "",
                good_first_issues: int = 0, help_wanted_issues: int = 0,
                min_size_kb: int = 0, max_size_kb: int = 0,
                min_topics: int = 0, max_topics: int = 0,
                min_issues: int = 0,
                today: date | None = None) -> str:
    """Build a GitHub search query for recently created, starred repos."""
    if days < 1:
        raise ValueError("days must be >= 1")
    # An absurd window (e.g. --days 1000000000) used to crash with a
    # raw OverflowError from timedelta instead of a friendly error;
    # 100 years already covers all of GitHub history many times over.
    if days > 36500:
        raise ValueError("days must be <= 36500")
    if min_stars < 0:
        raise ValueError("min_stars must be >= 0")
    if max_stars < 0:
        raise ValueError("max_stars must be >= 0 (0 means no upper bound)")
    if max_stars and max_stars < min_stars:
        raise ValueError("max_stars must be >= min_stars")
    if min_forks < 0:
        raise ValueError("min_forks must be >= 0")
    if max_forks < 0:
        raise ValueError("max_forks must be >= 0 (0 means no upper bound)")
    if max_forks and max_forks < min_forks:
        raise ValueError("max_forks must be >= min_forks")
    if active_days < 0:
        raise ValueError("active_days must be >= 0")
    if active_days > 36500:
        raise ValueError("active_days must be <= 36500")
    if min_size_kb < 0:
        raise ValueError("min_size_kb must be >= 0")
    if max_size_kb < 0:
        raise ValueError("max_size_kb must be >= 0 (0 means no upper bound)")
    if max_size_kb and max_size_kb < min_size_kb:
        raise ValueError("max_size_kb must be >= min_size_kb")
    if good_first_issues < 0:
        raise ValueError("good_first_issues must be >= 0")
    if help_wanted_issues < 0:
        raise ValueError("help_wanted_issues must be >= 0")
    if min_topics < 0:
        raise ValueError("min_topics must be >= 0")
    if max_topics < 0:
        raise ValueError("max_topics must be >= 0 (0 means no upper bound)")
    if max_topics and max_topics < min_topics:
        raise ValueError("max_topics must be >= min_topics")
    if min_issues < 0:
        raise ValueError("min_issues must be >= 0")
    # --topic was the one slug filter left unvalidated (unlike
    # --exclude-topic): a value with spaces or a colon was quoted /
    # passed through as search syntax and silently matched nothing.
    topic = topic.strip().lower()
    if topic and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,49}", topic):
        raise ValueError(
            "topic must be a GitHub topic slug such as 'ai' or "
            "'machine-learning'")
    owner = owner.strip()
    if owner and not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", owner):
        raise ValueError(
            "owner must be a GitHub username or organization name")
    exclude_owner = exclude_owner.strip()
    if exclude_owner and not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", exclude_owner):
        raise ValueError(
            "exclude_owner must be a GitHub username or organization name")
    if exclude_owner and exclude_owner.lower() == owner.lower():
        raise ValueError("exclude_owner must differ from owner")
    # --language / --exclude-language were the filters left
    # unvalidated: a colon (e.g. "python:stars:>0") passed through
    # as extra search syntax instead of a language name. Real
    # language names are letters/digits plus + # . - and spaces
    # (C++, C#, Objective-C, Jupyter Notebook).
    language = " ".join(language.replace('"', " ").split())
    if language and not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9+#. -]*", language):
        raise ValueError(
            "language must be a GitHub language name such as "
            "'Python' or 'Jupyter Notebook'")
    exclude_language = " ".join(exclude_language.replace('"', " ").split())
    if exclude_language and not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9+#. -]*", exclude_language):
        raise ValueError(
            "exclude_language must be a GitHub language name such as "
            "'Python' or 'Jupyter Notebook'")
    if exclude_language and exclude_language.lower() == language.lower():
        raise ValueError("exclude_language must differ from language")
    license = license.strip().lower()
    if license and not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", license):
        raise ValueError(
            "license must be a GitHub license slug such as 'mit' or "
            "'apache-2.0'")
    exclude_license = exclude_license.strip().lower()
    if exclude_license and not re.fullmatch(
            r"[a-z0-9][a-z0-9.+-]*", exclude_license):
        raise ValueError(
            "exclude_license must be a GitHub license slug such as "
            "'mit' or 'apache-2.0'")
    if exclude_license and exclude_license == license:
        raise ValueError("exclude_license must differ from license")
    exclude_topic = exclude_topic.strip().lower()
    if exclude_topic and not re.fullmatch(
            r"[a-z0-9][a-z0-9-]{0,49}", exclude_topic):
        raise ValueError(
            "exclude_topic must be a GitHub topic slug such as "
            "'awesome-list'")
    if exclude_topic and exclude_topic == topic:
        raise ValueError("exclude_topic must differ from topic")
    today = today or date.today()
    since = today - timedelta(days=days)
    parts = [f"created:>{since.isoformat()}", f"stars:>={min_stars}"]
    if max_stars:
        parts.append(f"stars:<={max_stars}")
    if min_forks:
        parts.append(f"forks:>={min_forks}")
    if max_forks:
        parts.append(f"forks:<={max_forks}")
    if language:
        parts.append(_qualifier("language", language))
    if exclude_language:
        parts.append("-" + _qualifier("language", exclude_language))
    if topic:
        parts.append(f"topic:{topic}")
    if exclude_topic:
        parts.append(f"-topic:{exclude_topic}")
    if exclude_archived:
        parts.append("archived:false")
    if license:
        parts.append(f"license:{license}")
    if exclude_license:
        parts.append(f"-license:{exclude_license}")
    if exclude_forks:
        parts.append("fork:false")
    if owner:
        parts.append(f"user:{owner}")
    if exclude_owner:
        parts.append(f"-user:{exclude_owner}")
    if good_first_issues:
        parts.append(f"good-first-issues:>={good_first_issues}")
    if help_wanted_issues:
        parts.append(f"help-wanted-issues:>={help_wanted_issues}")
    if min_size_kb:
        parts.append(f"size:>={min_size_kb}")
    if max_size_kb:
        parts.append(f"size:<={max_size_kb}")
    if min_topics:
        parts.append(f"topics:>={min_topics}")
    if max_topics:
        parts.append(f"topics:<={max_topics}")
    if min_issues:
        parts.append(f"issues:>={min_issues}")
    if active_days:
        pushed_since = today - timedelta(days=active_days)
        parts.append(f"pushed:>{pushed_since.isoformat()}")
    keyword = " ".join(keyword.replace('"', " ").split())
    exclude_keyword = " ".join(exclude_keyword.replace('"', " ").split())
    if exclude_keyword and exclude_keyword.lower() == keyword.lower():
        raise ValueError("exclude_keyword must differ from keyword")
    if keyword:
        parts.append(_keyword_term(keyword))
    if exclude_keyword:
        parts.append("-" + _keyword_term(exclude_keyword))
    return " ".join(parts)


def _as_count(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _as_text(value, default: str = "") -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return default
    return str(value)


def parse_repos(payload: dict) -> list[Repo]:
    items = payload.get("items", []) if isinstance(payload, dict) else []
    if not isinstance(items, list):
        items = []
    repos = []
    for item in items:
        if not isinstance(item, dict):
            continue
        topics = item.get("topics") or []
        if isinstance(topics, str):
            # A bare string used to explode into one topic per character.
            topics = [topics]
        elif not isinstance(topics, (list, tuple)):
            topics = []
        repos.append(Repo(
            full_name=_as_text(item.get("full_name")),
            html_url=_as_text(item.get("html_url")),
            # Collapse whitespace: raw newlines would break the Markdown table.
            # Non-string values (null/number) used to crash .split()/render.
            description=" ".join(_as_text(item.get("description")).split()),
            stars=_as_count(item.get("stargazers_count")),
            forks=_as_count(item.get("forks_count")),
            language=_as_text(item.get("language"), "-") or "-",
            created_at=_as_text(item.get("created_at"))[:10],
            topics=[str(t) for t in topics],
        ))
    return repos


SORT_FIELDS = ("stars", "forks", "updated")
ORDER_FIELDS = ("asc", "desc")


def fetch_repos(query: str, limit: int = 20, token: str = "",
                sort: str = "stars", order: str = "desc") -> list[Repo]:
    if sort not in SORT_FIELDS:
        raise ValueError(f"sort must be one of {SORT_FIELDS}, got {sort!r}")
    if order not in ORDER_FIELDS:
        raise ValueError(
            f"order must be one of {ORDER_FIELDS}, got {order!r}")
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100 (GitHub API cap)")
    params = urllib.parse.urlencode(
        {"q": query, "sort": sort, "order": order, "per_page": limit})
    request = urllib.request.Request(
        f"{API_URL}?{params}",
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": "github-hotspot-tracker"})
    token = token or os.environ.get("GITHUB_TOKEN", "")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    return parse_repos(_get_json(request))


class HotspotError(RuntimeError):
    """Raised when the GitHub API cannot be reached or rejects the query."""


def _retry_after_seconds(wait, delay: float) -> float:
    """Seconds to wait from a Retry-After header, else the backoff.

    The header is either delay-seconds (fractional values such as "0.5"
    are honored) or an HTTP-date; the date form used to fall through to
    the full backoff even when it named a sooner retry time.
    """
    if not wait:
        return delay
    try:
        return max(0.0, float(wait))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(wait)
    except (TypeError, ValueError):
        return delay
    if when is None:
        return delay
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


def _get_json(request, retries: int = 3, sleep=time.sleep) -> dict:
    """GET JSON with backoff on rate limits (403/429) and 5xx errors.

    Honors the Retry-After header when GitHub sends one; otherwise waits
    2s, 4s, 8s... Non-retryable errors raise HotspotError with a hint.
    """
    delay = 2.0
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429) and attempt < retries:
                wait = exc.headers.get("Retry-After") if exc.headers else None
                wait_s = _retry_after_seconds(wait, delay)
                sleep(wait_s)
                delay *= 2
                continue
            if exc.code >= 500 and attempt < retries:
                sleep(delay)
                delay *= 2
                continue
            hint = (" (rate limited — set GITHUB_TOKEN to raise the limit)"
                    if exc.code in (403, 429) else "")
            raise HotspotError(
                f"GitHub API error {exc.code}: {exc.reason}{hint}") from exc
        except urllib.error.URLError as exc:
            if attempt < retries:
                sleep(delay)
                delay *= 2
                continue
            raise HotspotError(f"network error: {exc.reason}") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            # A truncated or non-JSON body (e.g. a proxy error page)
            # used to escape as a raw traceback instead of HotspotError.
            if attempt < retries:
                sleep(delay)
                delay *= 2
                continue
            raise HotspotError(
                f"GitHub API returned invalid JSON: {exc}") from exc
        except (OSError, http.client.HTTPException) as exc:
            # Connection reset / timeout / incomplete read mid-response
            # is not a URLError, so it used to escape as a traceback.
            if attempt < retries:
                sleep(delay)
                delay *= 2
                continue
            raise HotspotError(f"network error: {exc}") from exc
    raise HotspotError("GitHub API request failed after retries")


def render_markdown(repos: list[Repo], title: str = "GitHub Hotspots") -> str:
    lines = [f"# {title}", ""]
    if not repos:
        lines.append("_No repositories matched._")
        return "\n".join(lines) + "\n"
    lines += ["| Repository | Stars | Forks | Language | Created | Description |",
              "|---|---:|---:|---|---|---|"]
    for repo in repos:
        # Escape pipes in every cell: an unescaped "|" in the name or
        # language would split the row into extra table columns.
        # Brackets would end the link text early; parentheses or spaces
        # in the URL would end the link destination early.
        # Collapse whitespace too: a newline in the name/language
        # would split the table row across lines.
        name = (" ".join(repo.full_name.split()).replace("|", "\\|")
                .replace("[", "\\[").replace("]", "\\]"))
        url = (repo.html_url.replace(" ", "%20")
               .replace("(", "%28").replace(")", "%29")
               .replace("|", "%7C")
               .replace("\n", "%0A").replace("\r", "%0D"))
        # The Created cell was the one cell left unescaped: a pipe or
        # newline in it split the row into extra columns/lines.
        created = " ".join(repo.created_at.split()).replace("|", "\\|")
        lang = " ".join(repo.language.split()).replace("|", "\\|")
        desc = repo.description.replace("|", "\\|") or "-"
        lines.append(
            f"| [{name}]({url}) | {repo.stars} | "
            f"{repo.forks} | {lang} | {created} | {desc} |")
    return "\n".join(lines) + "\n"


def render_json(repos: list[Repo]) -> str:
    return json.dumps([repo.__dict__ for repo in repos],
                      ensure_ascii=False, indent=2) + "\n"


def _csv_safe(value: str) -> str:
    """Neutralize spreadsheet formula injection in text cells.

    Descriptions are attacker-controlled: a cell starting with =, +, -
    or @ (optionally after whitespace) is evaluated as a formula when
    the CSV is opened in Excel/Sheets. Prefixing a single quote forces
    it to be treated as plain text.
    """
    if value.lstrip()[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def render_csv(repos: list[Repo]) -> str:
    """Render repos as CSV (RFC 4180 quoting via the csv module)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["repository", "url", "stars", "forks", "language",
                     "created", "topics", "description"])
    for repo in repos:
        # The url/created cells were the ones left unguarded: a value
        # starting with =/+/-/@ would run as a formula in a spreadsheet.
        writer.writerow([_csv_safe(repo.full_name),
                         _csv_safe(repo.html_url),
                         repo.stars, repo.forks, _csv_safe(repo.language),
                         _csv_safe(repo.created_at),
                         _csv_safe(";".join(repo.topics)),
                         _csv_safe(repo.description)])
    return buf.getvalue()
