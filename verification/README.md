# Garage verification pilot

This is an **experimental, synthetic-lab-only** one-shot verification capability
for integration with Garage. It does not alter `agentic.py`, the interactive
experience, or the existing pipeline stages. In particular, it does not change
stage 06's post-merge recheck. The new pre-merge check must be reviewed by the
verification maintainer before being adopted as product governance.

The pilot runs a reviewed two-request HTTP recipe: a benign control followed by
a probe. It records the actual HTTP status and which expected marker was seen,
without storing the response body or the target address. A successful baseline
may be `confirmed`; a candidate may be `not_reproduced`. A failed control,
ambiguous response, timeout or unreachable service is `inconclusive`. A
malformed, unapproved or out-of-scope request is `blocked`. **None of these
statuses automatically publishes proof or merges code.**

The actual test is deterministic and is not a general-purpose scanner. Its
result records provider `none`. Optionally, a **separate** pinned Copilot CLI
container receives only a small allowlisted set of result facts and produces a
private advisory. It cannot determine the test outcome, grant approval, or
publish proof. This advisory does not run the full interactive agent workflow.
The included tests use the real CLI against a fake local model; authentication,
policy and a real hosted-model call have **not** been verified. GitHub App
installation credentials must not be assumed to authenticate Copilot. Do not
use this pilot for real applications or production data.

HTTP recipe expectations accept either `body_contains` or `body_equals` along
with a status. Use exact matching when a partial response could hide additional
disclosure; mismatches remain inconclusive rather than proving a fix.

## Placement and integration

The executor and request contracts live in `tools/verification/`. The
`verification` package preserves the existing Garage command,
`python -m verification.cli`. Development fixtures live under `test/`.
Dockerfiles live in `containers/verification/`; Garage build commands must use
those paths.

The `build` subcommand only assembles the request, approval, target and recipe
records for a trusted coordinator. It does not authenticate the approver, and
the approval it builds must reflect a human decision made on the exact recipe
shown.

Garage may call the same verifier for a baseline and for a candidate before
merge. Stage 06 remains a separate, post-merge recheck. Results are
evidence for review, not an automatic finding closure or merge decision.
Application-specific recipes should eventually be reviewed and stored under
`knowledge/apps/<app>/`; the current pilot takes an explicit recipe file and
does not yet discover recipes there. Existing governance rules apply, but a
JSON approval record is not authenticated and does not establish trust in an
unattended service. Do not use it as a production authorization mechanism.
Recording these results in `ops/runs/` is not yet integrated; agree on a safe
record format and retention before enabling it.

## Run the synthetic Docker demo

### Manual GitHub Actions validation

The `Manual pilot verification` workflow runs only when a maintainer adds the
`run-verification` label to a same-repository PR targeting `dev`. It does not
run on pushes, PR creation or review comments. Adding the workflow does not
start validation. No workflow dispatch file on `main` is required.

To activate it, open PR #2, use **Labels**, and add `run-verification`.
Then open **Checks**, or **Actions > Manual pilot verification**. It runs
three independent jobs on fresh GitHub-hosted Ubuntu runners: unit tests,
the HTTP demo and the Playwright browser demo. It checks out the exact PR
head SHA, not the synthetic merge commit. The workflow token is read-only,
checkout credentials are not persisted, and no application secrets are used.
The commands create only disposable synthetic Docker fixtures on those runners.

Require actual success in all three jobs. Other label events skip the jobs;
a skipped job is not validation evidence. Each activated job uploads its
expected/checked-out SHA, command, outcome, log and available result JSON,
including on failure while the runner remains available. Artifacts expire
after seven days. A failed command piped through `tee` still fails the job.

For a new head commit, remove and re-add the label. Re-running an older
workflow repeats its original event SHA; it does not validate the new head.
Inspect the recorded SHA before using the results in a review.

This workflow does not run the optional Copilot provider or any real application.
Those need separately approved Garage/application checkouts and exact
revisions. Green checks here do not claim those tests ran, authenticate a
grant, attest a deployed build, close a finding or authorize a merge.

On a Linux host (or WSL) with Python 3, Bash, Git, and a running Docker daemon:

```sh
bash test/verification-pilot/run_demo.sh
```

The script builds a verifier image and a tiny synthetic lab image, starts each
lab on an internal Docker network, and runs a fresh non-root verifier for the
baseline and candidate. It removes its containers, network and image tags, and
prints the directory containing the two private result files. Base-image and
build-cache layers may remain. Its generated approvals and identities are **demo values**;
they are not real approvals. Its default revisions are placeholders, not build
attestations. The test never needs a GitHub token or model credential.

The image pins its Python base digest, contains only this capability and the
existing host reconnaissance scripts, and excludes `knowledge/`, benchmarks,
and previous findings. The demo uses a read-only root filesystem, drops Linux
capabilities, limits resources, and does not mount the Docker socket. A runtime
UID/GID matching the non-root caller allows the local result mount to be written.
Container resource controls and networking depend on the host. Update and
review the pinned base image through the usual image maintenance process.

To exercise the real Copilot CLI against a fake local model, with no token or
external model request:

```sh
bash test/verification-copilot/run_demo.sh
```

The Copilot image downloads version `1.0.106` from the official package
registry and checks a pinned SHA-512 before installation. The fake model
rejects requests with exposed tools or example private issue, approval, and
target information. It is a test fixture, not an AI model. The Garage
end-to-end test also runs the two containers on separate internal networks.

## Experimental Playwright browser verifier

The separate `containers/verification/Dockerfile.verifier-browser` image adds a non-interactive
Playwright/Chromium executor. It uses the same request, independently supplied
approval, target and sanitized result envelope as the HTTP executor. A recipe
whose schema is `csbc.verification.browser-recipe/v1` selects this
executor. The ordinary HTTP image and recipes remain supported. This is a
synthetic lab capability, not the full interactive agent.

Run the local browser fixture with:

```sh
bash test/verification-pilot/run_browser_demo.sh
```

The demo exercises a form in disposable baseline and candidate containers,
plus a failed control and an out-of-scope browser request. It does not access
any real application. Results are stored in the printed temporary
directory; demo identities, approvals and revisions are placeholders. The image
pins the official Playwright base digest and matching Playwright version.

`test/verification-pilot/make_browser_records.py` shows the browser recipe. The
control navigates to an exact approved path and checks a visible element. An
ordered list of at most 80 reviewed actions can navigate to an approved path,
click, fill, select an option, check a checkbox, draw a synthetic signature, or wait for an element. A
final observation compares bounded markers against the element's text, HTML,
or input value. Selectors and synthetic form values belong to the separately
approved recipe; issue text cannot supply executable code. No arbitrary
JavaScript, shell commands, file uploads, login credentials, screenshots or raw
page contents are accepted as proof. A matching control and exactly one probe
marker produce `confirmed` or `not_reproduced`; failures and ambiguity are
`inconclusive`. These outcomes still require independent human review.

Every intercepted HTTP request must match the approved origin, exact path and
method, fit the request limit, and occur before approval expiry. Redirects,
WebSockets, service workers and downloads are unsupported. A fixed query string
can be included as part of an exact approved route; query values must contain
only synthetic data. Credential-like query keys are rejected, but that check
cannot recognize every possible secret.
The browser runs non-root with its Chromium sandbox enabled. The sample Docker
launch uses `test/verification-pilot/browser-seccomp.json`, derived from
[Playwright's v1.55.0 Docker profile](https://github.com/microsoft/playwright/blob/v1.55.0/utils/docker/seccomp_profile.json),
with `chroot` additionally allowed for the sandbox on this host; capabilities
remain dropped. Review that profile and the underlying host before adoption.
Routing cannot enforce all network activity or prevent compromised browser
processes from bypassing it: use independent egress restrictions and a
dedicated isolated lab network. The target and recipe digests bind records,
not an attested deployment or authenticated approval.

## Interface and records

The trusted coordinator supplies four separate JSON files and a private output
directory to `python3 -m verification.cli verify`:

```sh
python3 -m verification.cli verify --request /input/request.json \
  --approval /input/approval.json --target /input/target.json \
  --recipe /input/recipe.json --output-dir /output
```

The request identifies the repository, issue, finding, full revision, phase,
target and recipe references, approval reference, and verifier/implementer
references. It cannot contain a target URL, a command, or an inline approval.
The separately supplied approval names an owner and approver, expiry, exact
subject and phase, allowed paths and methods, lab identity/data class, and
request/time limits. It also contains SHA-256 digests binding the exact target
and recipe records. Compute the digest using
`python3 -m verification.cli digest --file <record.json>`; the canonical form
is sorted-key compact JSON, ASCII escaped, without a trailing newline.

Target and recipe records are resolved by the trusted coordinator, not issue
text. Only an HTTP(S) origin, synthetic lab data, anonymous identity, two
approved GET paths and bounded response markers are supported. Redirects are
not followed. Before accessing the target, the verifier invokes the existing
`tools/recon.sh` and refuses root or known privileged groups. The approval is
rechecked immediately before each request, and a POSIX wall-clock timer and
response-size limit bound the execution. GET may still have effects on an
application; the owner must approve the exact operations.

For an accepted run, `/output/<run-id>/result.json` includes the phase,
subject, approval and participant references, record digests, timestamps,
sanitized control/probe outcomes, runtime capability/version, and limitations.
Each run has its own directory and does not overwrite a previous run. The
command prints a small JSON summary. Exit codes are 0 for a completed
`confirmed` or `not_reproduced` result, 2 for `inconclusive`, 3 for `blocked`,
and 4 if a result cannot be persisted. Interrupted processes may leave no final
result and must be investigated rather than interpreted as success.

`test/verification-pilot/make_records.py` produces complete synthetic examples for
the demo. The Garage integration is documented in the companion AI Garage
checkout at the Garage verification guide; its end-to-end test exercises the request,
container, reviewed draft, and freshness check together.

## Trust and limitations

- Comparing approval JSON does not authenticate its origin or prove that a
  named owner approved it. A real coordinator needs an independently
  authenticated, access-controlled approval source and separate participants.
  Issue labels, issue text, and verifier-generated records are not approvals.
- The target record's lab classification and revision are assertions. The
  operator must separately verify the deployed build and network isolation.
  A digest binds the approved record; it does not attest the reachable server.
- A Docker internal network is not a complete security boundary by itself.
  Use a dedicated ephemeral environment with only the approved target, no
  shared credentials, and independent network enforcement.
- The Copilot container receives only a phase, run ID, outcome and bounded
  control/probe facts; it does not receive the issue, target or approval
  records. Its private advisory is untrusted model output and is never used to
  create a verdict. The pinned CLI is called without custom instructions, MCP
  servers or tool grants. A tested `__none__` tool allowlist is a workaround
  for an upstream empty-allowlist issue, not a stable security guarantee; the
  separate container, limited inputs and network policy are also required.
- For a real Copilot service, a trusted operator must supply an approved
  `COPILOT_GITHUB_TOKEN` and a separate, restricted provider network. A Docker
  daemon administrator can inspect environment variables of a running
  container. Use short-lived credentials, appropriate host controls and a
  verified credential mechanism before any real deployment. The pilot has not
  exercised a real hosted Copilot account or model.
- The proof gate checks metadata and Git ancestry, not the authenticity of a
  result, reviewer, deployed build, or approval. Store inputs and results in a
  protected location; an authorized human must review them and the disclosure
  policy before publishing even a minimal proof record.
- Garage's token-protected loopback service and local coordinator are a first
  pilot, not a durable distributed queue, production authentication system,
  secrets manager, cancellation service, or production deployment. The
  full tool-using agent, hosted-provider validation, trustworthy target
  attestation, revocation, controlled evidence retention, and operational
  ownership remain future work.

Run the offline tests from the repository root:

```sh
python3 -m unittest discover -s evaluation -p 'test_*.py'
```

Develop on a feature branch based on `dev` and propose the changes back to
`dev` for maintainer review. The `main` snapshot has separate history and
requires an owner-approved promotion approach; do not merge or copy development
findings into it automatically.
