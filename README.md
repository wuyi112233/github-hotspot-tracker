# GitHub Hotspot Tracker / GitHub 热点追踪

Find fast-rising open-source repositories on GitHub and turn them into a
clean Markdown, JSON or CSV brief — useful for a daily/weekly open-source digest.

查找 GitHub 上快速走红的开源仓库，生成简洁的 Markdown / JSON / CSV 简报，
适合做每日 / 每周开源热点汇总。

## Features / 功能

- Queries the public GitHub Search API — no account required
  （使用 GitHub 公开搜索接口，无需账号）
- Filter by creation window, star range (`--min-stars`/`--max-stars`),
  fork range (`--min-forks`/`--max-forks`), language, topic (include via `--topic`,
  exclude noise via `--exclude-topic`), keyword, license (include via
  `--license`, exclude via `--exclude-license`), owner
  (include via `--owner`, exclude via `--exclude-owner`), keyword
  (include via `--keyword`, exclude via `--exclude-keyword`), language
  exclusion via `--exclude-language`, beginner-friendly issues
  (`--good-first-issues`/`--help-wanted-issues`), repository size
  range in KB (`--min-size-kb`/`--max-size-kb`), topic-count range
  (`--min-topics`/`--max-topics`), open-issue count
  (`--min-issues`), recent push
  activity, archived and fork status
  （按创建时间、星标区间、最低 fork、语言、主题、关键词、许可证、作者/组织、近期推送过滤，可排除已归档仓库与 fork）
- Rank by `--sort stars|forks|updated` with `--order asc|desc`
  （可按星标 / fork / 最近更新排序，`asc` 可看刚过门槛的潜力项目）
- Markdown table, JSON or CSV output, to stdout or a file
  （Markdown 表格、JSON 或 CSV 输出，可写文件）
- Standard library only, Python ≥ 3.10 （仅标准库）
- Optional `GITHUB_TOKEN` environment variable raises the rate limit
  （可选环境变量提高接口限额）
- Automatic retry with backoff on rate limits (403/429) and 5xx errors,
  honoring `Retry-After` （限流自动重试退避，友好报错）

## Usage / 用法

```bash
# Repos created in the last 7 days with at least 50 stars
PYTHONPATH=src python3 -m github_hotspot_tracker --days 7 --min-stars 50

# Python AI projects from the last 30 days, as JSON, saved to a file
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 30 --language Python --topic ai \
  --format json --output hotspots.json

# Most-forked Python repos from the last 14 days
PYTHONPATH=src python3 -m github_hotspot_tracker --days 14 --language Python --sort forks

# Only repos people are already forking (at least 10 forks)
PYTHONPATH=src python3 -m github_hotspot_tracker --days 7 --min-forks 10

# Keyword phrase, skipping archived repos
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 14 --keyword "agent memory" --exclude-archived

# MIT-licensed originals only (no forks)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 14 --license mit --exclude-forks

# Only one owner's recent repos
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 30 --min-stars 10 --owner openai

# Created in the last 30 days and still actively pushed to
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 30 --active-days 7

# Hidden gems: least-starred repos that still clear 50 stars
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --min-stars 50 --order asc

# Star range: rising but not yet huge (50-500 stars)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --min-stars 50 --max-stars 500

# Fork range: some traction, not yet a big ecosystem (5-100 forks)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --min-forks 5 --max-forks 100

# Skip one noisy owner
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --exclude-owner some-bot

# Skip one dominant language
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --exclude-language Python

# Skip awesome-list noise
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --exclude-topic awesome-list

# Skip one license family (e.g. copyleft)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --exclude-license gpl-3.0

# Agent projects, but not tutorials
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --keyword agent --exclude-keyword tutorial

# Beginner-friendly: at least 3 good first issues open
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 30 --good-first-issues 3

# Projects actively asking for help: at least 2 help-wanted issues
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 30 --help-wanted-issues 2

# Skip empty placeholders and huge monorepos (100 KB - 10 MB)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --min-size-kb 100 --max-size-kb 10240

# Well-tagged projects only (at least 3 topics)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --min-topics 3

# Topic-count range: tagged, but not tag-stuffed (2-10 topics)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --min-topics 2 --max-topics 10

# Active discussion, not just stars (at least 5 open issues)
PYTHONPATH=src python3 -m github_hotspot_tracker \
  --days 7 --min-issues 5

# CSV for spreadsheets
PYTHONPATH=src python3 -m github_hotspot_tracker --format csv --output hotspots.csv
```

Or install it: `pip install .` then run `github-hotspot-tracker`.

## Tests / 测试

```bash
python3 -m unittest discover -s tests -v
```

## Example / 示例

See [examples/sample-output.md](examples/sample-output.md).

## License / 许可证

MIT — see [LICENSE](LICENSE).
