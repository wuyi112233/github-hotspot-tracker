"""Command-line interface."""

from __future__ import annotations

import argparse
import sys

from .core import HotspotError, build_query, fetch_repos, render_csv, render_json, render_markdown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="github-hotspot-tracker",
        description="Find fast-rising GitHub repositories and print a brief.")
    parser.add_argument("--days", type=int, default=7,
                        help="only repos created within N days (default 7)")
    parser.add_argument("--min-stars", type=int, default=50)
    parser.add_argument("--max-stars", type=int, default=0,
                        help="only repos with at most N stars "
                             "(0 = no upper bound); pair with --min-stars "
                             "to bracket a star range")
    parser.add_argument("--min-forks", type=int, default=0,
                        help="only repos with at least N forks (default 0)")
    parser.add_argument("--max-forks", type=int, default=0,
                        help="only repos with at most N forks "
                             "(0 = no upper bound); pair with --min-forks "
                             "to bracket a fork range")
    parser.add_argument("--language", default="")
    parser.add_argument("--topic", default="")
    parser.add_argument("--keyword", default="",
                        help="free-text term or phrase to match in name/description")
    parser.add_argument("--exclude-keyword", default="",
                        help="skip repos matching this term or phrase, "
                             "e.g. tutorial")
    parser.add_argument("--exclude-archived", action="store_true",
                        help="skip archived repositories")
    parser.add_argument("--license", default="",
                        help="only repos with this license slug, e.g. mit")
    parser.add_argument("--exclude-forks", action="store_true",
                        help="skip forked repositories, originals only")
    parser.add_argument("--owner", default="",
                        help="only repos owned by this user or organization")
    parser.add_argument("--exclude-topic", default="",
                        help="skip repos with this topic slug, "
                             "e.g. awesome-list")
    parser.add_argument("--exclude-owner", default="",
                        help="skip repos owned by this user or organization")
    parser.add_argument("--exclude-language", default="",
                        help="skip repos in this language, e.g. Python")
    parser.add_argument("--exclude-license", default="",
                        help="skip repos with this license slug, e.g. gpl-3.0")
    parser.add_argument("--good-first-issues", type=int, default=0,
                        help="only repos with at least N issues labeled "
                             "good first issue (0 = off); handy for "
                             "finding beginner-friendly projects")
    parser.add_argument("--help-wanted-issues", type=int, default=0,
                        help="only repos with at least N issues labeled "
                             "help wanted (0 = off); handy for finding "
                             "projects actively asking for contributors")
    parser.add_argument("--min-size-kb", type=int, default=0,
                        help="only repos at least N KB in size "
                             "(default 0); skips empty placeholder repos")
    parser.add_argument("--max-size-kb", type=int, default=0,
                        help="only repos at most N KB in size "
                             "(0 = no upper bound); pair with "
                             "--min-size-kb to bracket a size range, "
                             "e.g. skip huge monorepos")
    parser.add_argument("--min-topics", type=int, default=0,
                        help="only repos with at least N topics "
                             "(0 = off); well-tagged projects are "
                             "easier to classify in a brief")
    parser.add_argument("--max-topics", type=int, default=0,
                        help="only repos with at most N topics "
                             "(0 = no upper bound); pair with "
                             "--min-topics to bracket a topic range, "
                             "e.g. skip tag-stuffed repos")
    parser.add_argument("--min-issues", type=int, default=0,
                        help="only repos with at least N open issues "
                             "(0 = off); surfaces projects with active "
                             "discussion, not just stars")
    parser.add_argument("--active-days", type=int, default=0,
                        help="only repos pushed to within N days (0 = off)")
    parser.add_argument("--limit", type=int, default=20,
                        help="max repos to return, 1-100 (default 20)")
    parser.add_argument("--sort", choices=["stars", "forks", "updated"],
                        default="stars",
                        help="rank by stars, forks or recent update")
    parser.add_argument("--order", choices=["asc", "desc"], default="desc",
                        help="ranking direction (default desc; asc surfaces "
                             "the least-starred repos above the threshold)")
    parser.add_argument("--format", choices=["markdown", "json", "csv"],
                        default="markdown")
    parser.add_argument("--output", default="",
                        help="write to this file instead of stdout")
    args = parser.parse_args(argv)

    try:
        query = build_query(days=args.days, min_stars=args.min_stars,
                            max_stars=args.max_stars,
                            language=args.language, topic=args.topic,
                            min_forks=args.min_forks, max_forks=args.max_forks,
                            keyword=args.keyword,
                            exclude_archived=args.exclude_archived,
                            license=args.license,
                            exclude_forks=args.exclude_forks,
                            owner=args.owner,
                            active_days=args.active_days,
                            exclude_topic=args.exclude_topic,
                            exclude_owner=args.exclude_owner,
                            exclude_language=args.exclude_language,
                            exclude_license=args.exclude_license,
                            exclude_keyword=args.exclude_keyword,
                            good_first_issues=args.good_first_issues,
                            help_wanted_issues=args.help_wanted_issues,
                            min_size_kb=args.min_size_kb,
                            max_size_kb=args.max_size_kb,
                            min_topics=args.min_topics,
                            max_topics=args.max_topics,
                            min_issues=args.min_issues)
        repos = fetch_repos(query, limit=args.limit, sort=args.sort,
                            order=args.order)
    except ValueError as exc:
        parser.error(str(exc))
    except HotspotError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    render = {"json": render_json, "csv": render_csv}.get(
        args.format, render_markdown)
    text = render(repos)
    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            print(f"error: cannot write {args.output}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 1
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
