# Changelog

## 0.23.0 — 2027-01-02
- Add `--min-issues N` filter (`issues:>=N` in the search query,
  0 = off) to surface projects with active discussion, not just
  stars.
- Fix: `--language` / `--exclude-language` were the filters left
  unvalidated, so a value with a colon (e.g. `python:stars:>0`)
  passed through as extra search syntax instead of a language
  name; both are now validated (real names such as `C++`, `C#`
  and `Jupyter Notebook` still work).

## 0.22.0 — 2027-01-01
- Add `--max-topics` upper bound (`topics:<=N` in the search query,
  0 = no upper bound, validated against `--min-topics`) to bracket a
  topic-count range and skip tag-stuffed repositories.
- Fix: `--topic` was the one slug filter left unvalidated, so a value
  with spaces or a colon (e.g. `machine learning`) was quoted or
  passed through as search syntax and silently matched nothing; it is
  now validated and lowercased like `--exclude-topic`.

## 0.21.0 — 2026-12-31
- Add `--min-topics N` filter (`topics:>=N` in the search query,
  0 = off) to surface well-tagged projects that are easier to
  classify in a brief.
- Fix: the CSV url and created cells were the ones left without the
  formula-injection guard, so a value starting with `=`/`+`/`-`/`@`
  would run as a formula when opened in a spreadsheet; both are now
  neutralized like the other text cells.

## 0.20.0 — 2026-12-30
- Add `--min-size-kb` / `--max-size-kb` size range (`size:>=N` /
  `size:<=N` in the search query, 0 = off) to skip empty placeholder
  repos and huge monorepos that are slow to clone and review.
- Fix: an absurd `--days` / `--active-days` window (e.g. 1000000000)
  crashed with a raw `OverflowError` traceback from `timedelta`; both
  are now validated (<= 36500) and reported as a friendly error.

## 0.19.0 — 2026-12-29
- Add `--help-wanted-issues N` filter (`help-wanted-issues:>=N` in the
  search query, 0 = off) to surface projects actively asking for
  contributors, complementing `--good-first-issues`.
- Fix: the Markdown Created cell was the one cell left unescaped, so a
  pipe or newline in it split the table row, and a pipe in the URL
  added a column; both are now escaped / percent-encoded.

## 0.18.0 — 2026-12-28
- Add `--good-first-issues N` filter (`good-first-issues:>=N` in the
  search query, 0 = off) to surface beginner-friendly projects with
  issues a new contributor can pick up.
- Fix: a newline in the repository name or language split the
  Markdown table row across lines (and a newline in the URL broke
  the link); whitespace is now collapsed / percent-encoded.

## 0.17.0 — 2026-12-27
- Add `--exclude-keyword` filter (`-term` / `-"phrase"` in the search
  query, quoting syntax-like values and rejected when it equals
  `--keyword`) to drop noise such as tutorials from a brief.
- Fix: a malformed API item with null/number text fields, a non-list
  `items`, or a non-dict item crashed parsing/rendering; such values
  are now coerced or skipped safely.

## 0.16.0 — 2026-12-26
- Add `--exclude-license` filter (`-license:<slug>` in the search
  query, validated as a license slug and rejected when it equals
  `--license`) to drop one license family, e.g. copyleft, from a brief.
- Fix: a truncated or non-JSON API body, or a connection reset /
  incomplete read mid-response, escaped as a raw traceback; both are
  now retried with backoff and then reported as a one-line error.

## 0.15.0 — 2026-12-25
- Add `--exclude-language` filter (`-language:<name>` in the search
  query, quoted when the name contains spaces such as
  `Jupyter Notebook`, rejected when it equals `--language`) to drop
  one dominant language from a brief.
- Fix: a malformed API item whose `topics` is a bare string exploded
  into one topic per character, and a non-numeric star/fork count
  crashed parsing; both are now coerced safely.

## 0.14.0 — 2026-12-24
- Add `--exclude-owner` filter (`-user:<owner>` in the search query,
  validated against GitHub username/organization rules and rejected
  when it equals `--owner`) to drop one noisy user or organization
  from a brief.
- Fix: a keyword that is a bare boolean operator (`AND`/`OR`/`NOT`)
  or contains parentheses was passed through unquoted and acted as
  GitHub boolean grouping instead of search text; it is now quoted.

## 0.13.0 — 2026-12-23
- Add `--exclude-topic` filter (`-topic:<slug>` in the search query,
  validated as a topic slug and rejected when it equals `--topic`)
  to drop noise such as `awesome-list` from a brief.
- Fix: escape `[`/`]` in the repository name and percent-encode
  spaces/parentheses in its URL in the Markdown table; either could
  terminate the link early and break the row.

## 0.12.0 — 2026-12-22
- Add `--max-forks` upper bound (`forks:<=N` in the search query,
  0 = no bound, validated against `--min-forks`) so a run can bracket
  a fork range, mirroring `--max-stars`.
- Fix: a `Retry-After` header in HTTP-date form was ignored and the
  full backoff waited instead; it is now parsed and honored.

## 0.11.0 — 2026-12-21
- Add `--max-stars` upper bound (`stars:<=N` in the search query,
  0 = no bound, validated against `--min-stars`) so a run can bracket
  a star range — rising projects that are not yet huge.
- Fix: a fractional `Retry-After` header (e.g. `0.5`) was ignored and
  the full backoff waited instead; it is now parsed as float seconds.

## 0.10.0 — 2026-12-20
- Add `--order asc|desc` ranking direction (default `desc`); `asc`
  surfaces the least-starred repositories that still clear the
  `--min-stars` threshold — the hidden gems a top-N list hides.
- Fix: escape `|` in the repository name and language cells of the
  Markdown table too, not just the description; an unescaped pipe
  split the row into extra columns.

## 0.9.0 — 2026-12-19
- Add `--active-days` filter (`pushed:>DATE` in the search query) to keep
  only repositories with a push in the last N days, so fast-rising but
  already-abandoned projects can be skipped.
- Fix: a keyword such as `stars:>0` or `-spam` was passed through
  unquoted and acted as GitHub search syntax (qualifier injection /
  exclusion) instead of search text; such keywords are now quoted.

## 0.8.0 — 2026-12-18
- Add `--owner` filter (`user:<owner>` in the search query, validated
  against GitHub username/organization rules) to track one user or
  organization's new repositories.
- Fix: an unwritable `--output` path now prints a one-line
  `error: cannot write ...` message and exits 1 instead of a traceback.

## 0.7.0 — 2026-12-17
- Add `--license` filter (GitHub license slug such as `mit` or
  `apache-2.0`, validated and lowercased) and `--exclude-forks`
  (`fork:false`) to keep only original projects.
- Fix: neutralize spreadsheet formula injection in CSV output —
  description/topic cells starting with `=`, `+`, `-` or `@` are now
  prefixed with a single quote so Excel/Sheets treat them as text.

## 0.6.0 — 2026-12-16
- Add `--keyword` free-text filter (multi-word phrases are quoted) and
  `--exclude-archived` (`archived:false`) to skip dead projects.
- Fix: quote language/topic values containing spaces (e.g.
  `language:"Jupyter Notebook"`); unquoted, GitHub leaked the second
  word as a free-text term and returned wrong results.

## 0.5.0 — 2026-12-15
- Add `--min-forks` filter (`forks:>=N` in the search query) to surface
  repos people are already building on, not just starring.
- Fix: collapse whitespace in repository descriptions so embedded newlines
  no longer break the Markdown table.

## 0.4.0 — 2026-12-15
- Retry with exponential backoff on GitHub rate limits (403/429, honoring
  `Retry-After`), 5xx and transient network errors.
- Friendly one-line error messages (with a `GITHUB_TOKEN` hint when rate
  limited) instead of raw tracebacks.

## 0.3.0 — 2026-12-15
- Add `--sort stars|forks|updated` ranking.
- Validate inputs: `--days >= 1`, `--min-stars >= 0`, `--limit` within the
  GitHub API cap of 1-100; invalid values now print a clear error instead
  of a traceback or a nonsensical future-dated query.

## 0.2.0 — 2026-12-15
- Add CSV output (`--format csv`) for spreadsheet workflows, with proper
  quoting of descriptions containing commas or pipes.

## 0.1.0 — 2026-12-14
- Initial release: query the public GitHub Search API for fast-rising
  repositories and render a Markdown or JSON brief.
