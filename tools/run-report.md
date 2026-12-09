# Run report

`tools/run_report.py` turns a toolbox run bundle into a report. The report has
the run facts, one results table per tool, the findings, a "Not run" list,
disclaimers and a remaining-items checklist. The tool runs no scanner and
contacts no target.

```sh
python3 tools/run_report.py --run-dir DIR --out DIR
```

The tool writes `report.json` and `report.md`. It does not overwrite a
`report.*` file that it did not write.

## Run bundle

`manifest.json` (schema_version 1, at most 256 KiB) plus the evidence files it
names. `tools/toolbox/evidence.py` writes it. Unknown keys are refused.

| Key | Content |
|---|---|
| app, run, revision, actor | IDs, a 40 or 64 digit revision (or `not recorded`), a label |
| started_at, finished_at | ISO 8601 timestamps |
| scenarios | tool, name, status, expected, optional reason_code, result_file, target, note |
| tool_runs | Optional: tool, command, exit_code. Printed in the group heading of that tool |
| not_run | item, reason |
| findings | id, state, title, optional severity, evidence_files, anchors |
| approvals | kind, placeholder (true or false) |
| remaining | Checklist items: a string, or `{text, optional}` |
| evidence | Optional: more evidence paths |

Evidence paths are relative, use `A-Z a-z 0-9 _ . / -` and stay inside the
bundle. Only `.json`, `.txt` and `.log` files are evidence. `manifest.json` is
not evidence. Limits: 200 files, 1 MiB per file, 16 MiB in total, 200 list
items, JSON nesting depth 32 (manifest and result files).

`tool_runs[].command` uses the characters `A-Z a-z 0-9 _ . / space = : , + @ -`.
The heading reads `Scenarios: <tool> (<command>) -> exit N`. `note` is
printed in the Expected cell.

## Outputs

`report.json` (sorted keys, includes the evidence list with path, bytes and
SHA-256 per file, the `evidence.digest` over that list, `report_digest` and
`md_sha256`), `report.md` and a copy of the evidence under `evidence/`.
`md_sha256` is the SHA-256 of `report.md` with its report digest set to 64
zeros. It is inside the digested body. `report.md` ends with one line that
carries the report digest: `Report digest <digest>` in a code span. Files are
mode 0600 in a 0700 directory and are written atomically. A directory that
exists is not changed (no chmod). If `out/evidence` holds a file that this run
does not write, the tool refuses and writes nothing. Remove the stale file
first.

The report folder keeps the evidence under `<out>/evidence/<manifest path>`.
A toolbox bundle already names its files `evidence/...`, so the copy of a
toolbox file sits at `<out>/evidence/evidence/<file>`. This is expected. Do not
strip one level by hand: the hashes bind the listed path.

Two digests: the "Evidence digest" covers only the evidence file list. The
`report_digest` is the SHA-256 of the canonical report (sorted keys, compact,
ASCII) without `report_digest` and `evidence.digest`. Neither digest is a
signature: whoever can edit a report can recompute both. They find accidental
or careless edits only. The report has no generation time, so the same bundle
gives the same bytes.

### Approved route and ZAP crawl scope

An approved route is a path prefix. The route `/app` allows `/app` and every
path under `/app/`. It does not allow `/apple`. The route `/` allows every
path of the approved target, and the route `n/a` allows no path (see
`route_allows` in `tools/toolbox/scope.py`). The route is a prefix of the URL
path only. It is not a list of pages.

The crawl scope of a ZAP run is limited only by the start URL, the minutes and
the request budget. The approved route does not stop the crawler from
following links to other paths of the same target. Do not read an approved
route as a crawl boundary.

## Honesty rules

- Statuses: `confirmed`, `not_reproduced`, `inconclusive`, `blocked`. Finding
  states: `candidate`, `triaged`, `confirmed`, `fixed`, `rejected`.
- A confirmed scenario needs a result file that is a JSON object. Its
  `status` must equal the manifest status (and `expected`, if present). It must
  carry the result schema id `csbc.verification.result/v1`, a `phase` equal to
  the scenario name, an `executor.name` equal to the tool and a non-empty
  `limitations` list of strings. A confirmed or fixed finding needs each
  evidence file to be a JSON object with a `state` or `status` equal to the
  finding state, the result schema id and a non-empty `limitations` list. One
  result file cannot back two scenarios. A JSON file with a duplicate key, or
  with an integer of more than 100 digits, is refused. If a check fails, the
  tool fails closed (exit 2). Evidence of the toolbox uses signals only (never
  `confirmed`), so these rules do not apply to it.
- A status that differs from `expected` shows a cross mark, and the banner
  says MISMATCH. A match shows "matches expected (`status`)", with a check mark
  only when the status is `confirmed`.
- The banner is one of: `mismatch`, `empty`, `blocked`, `confirmed` (a
  confirmed scenario, or a confirmed or fixed finding) and `candidate`. A
  confirmed or fixed finding is never described as "nothing is confirmed".
  Items in `not_run` are added to the banner text. They do not change the
  banner. The report never says "pass".
- The `candidate` banner text follows the counts. "Candidate results only" is
  used only when a finding is `candidate` or `triaged`. Otherwise the text
  gives the not reproduced, inconclusive and rejected counts. A `confirmed`
  banner adds "Also: ..." with the not reproduced, inconclusive and open
  finding counts that are not zero.
- Placeholder approvals always render: they are not attestations and not real
  authorization. When any approval is a placeholder, the banner text ends with
  "Approvals on this run are placeholders, not authorization."
- The report never claims OWASP or CWE certification. Text that does is
  refused. Only tools with a scenario in the manifest appear.

## Safety

Text is normalised before the checks: zero-width and other format characters
are removed and the text is folded with NFKC. Bidirectional override
characters (U+202A to U+202E, U+2066 to U+2069) are refused. A value that looks
like a bearer token, private key, API key, JWT, credential URL, URL query
token, or a secret assignment (also as a quoted JSON key: cookie,
authorization, password, pwd, pass, sessionid, sid, token, secret, api key) is
refused. A credential word may sit inside a longer name (`db_password`,
`GITHUB_TOKEN`, `aws_secret_access_key`, `accessToken`). Short values after a
password key are refused. Command-line flags that carry a secret (`--password x`,
`--token x`, `-p x`, `-phunter2`, `-u user:pass`) are refused, also a URL with
an empty user (`redis://:pw@host`). In a JSON evidence file, any non-empty
value (text, number, list or object) under a credential-looking key is refused
unless it is exactly `[redacted]`. Hugging Face, Docker, PyPI, GitLab, webhook,
Stripe, Twilio, SendGrid, Google and similar token shapes are refused. Known
token shapes (AWS access key ids, GitHub, npm, Slack and generic API tokens,
JWTs, private key blocks) are refused. Each text is also scanned after URL
decoding, `\u` and `\x` unescaping, and a fold of common look-alike letters.
Base64 and hex looking tokens are decoded and scanned. Every pattern is
anchored and bounded, and the total scanned text of one run is capped, so a
hostile bundle cannot hold the CPU. Free text then passes `redact` from
`tools/run_record.py`.

Every identifier-class value (app, run, actor, tool, scenario name, finding
id, reason code, approval kind, anchors, file names) gets the same check. It
also refuses an email address, an IPv4 address, and a credential word followed
by a value-like tail (`password_is_hunter2`). The actor cannot hold `@`.

Evidence files must be valid UTF-8, hold no NUL and no Unicode format
character, and pass the same secret check (also on the parsed JSON text). They
must hold no email address, no internal IP address and no internal host name.
An internal IP address is a private or link-local IPv4 address, an IPv6
unique-local (fc00::/7), link-local (fe80::/10) or loopback (::1) address, or an
IPv4-mapped IPv6 form of one of these. An internal host name ends in
`.internal`, `.local`, `.corp`, `.lan`, `.home`, `.intranet`, `.private` or
`.localhost`. Manifest free text has these values replaced by a marker.
Evidence is copied unchanged, so it is refused, never redacted. HTML and SVG
are never evidence and are never linked.

In report.md, every free value is escaped, and the forms that GitHub turns into
links are broken: `scheme://`, `www.`, `mailto:`, `@` and a name that ends in a
top-level domain (the dot becomes `&#46;`). `_`, `~`, `*`, `[`, `]` and `|` are
escaped. A backtick is dropped inside a code span.

A target value is kept only if it is a short label. Otherwise only a hash is
stored. The hash uses a random salt for each run. The salt is not written, so
the hash cannot be brute-forced from the report. The hash is therefore the
same only inside one report, and not between runs. A missing, oversized,
traversing, symbolic-link or too deeply nested evidence path fails closed with
exit code 2 and nothing is written. No failure prints a traceback.

## Tests

`evaluation/test_run_report.py`, with the synthetic bundle in
`test/run-report/bundle/` and golden outputs in `test/run-report/expected/`.
