# Tools (Capabilities layer)

What this agent can do, beyond reading and writing files.

`pipeline/` owns workflow order. A tool call does not authorize a stage or expand its scope.
Before using a tool, check the current stage and governance preconditions. Mode B connectivity
and token tools also require an interactive confirmation at the point of use.
Their [bounded execution core](engine.md) now fails closed if run context,
stage, target/scope references or required recording is missing or invalid.
This is not signed owner authorization or a universal tool dispatcher.

| Tool | Use when | Owner approval needed? |
|------|----------|------------------------|
| `tools/recon.sh` | Before any scan, exploit, or remediation step: read-only host reconnaissance (current user, UID/groups, root-escalation risk, hostname, kernel/OS/architecture, filesystem path). Never modifies or deletes discovered host facts. Optional dev metadata goes only to the inherited run record. See `governance/rules.md`, "Never damage the host". | No |
| `tools/run_record.py`; `tools/observe.sh` | Dev-only local structured run metadata and explicit `observe_http` exchange hook. See [coverage and data limits](run-records.md). HTTP fragments retain only allowlisted protocol/header values; bodies stay omitted. No raw traffic, secrets, stdout/stderr capture, or stage orchestration. | Approved for this development MVP; see `knowledge/decisions/2026-11-05-development-observability.md`. No target or publication permission is granted. |
| `tools/stage-hooks.sh` | Explicit `stage_enter` and `stage_exit` records for stages 00–07. Uses the existing recorder. No readiness checks, stage transitions, output capture, or inferred acceptance. See [usage](run-records.md#explicit-stage-lifecycle-hooks). | Approved for local `dev` work; see `knowledge/decisions/2026-11-12-stage-lifecycle-hooks.md`. No target or publication permission. |
| `tools/stage_outputs.py` | Exclusive new app/run/finding/revision artifacts and exact digest validation. See [artifact I/O](stage-outputs.md). Does not choose stages, authenticate human decisions, or run tests. | Approved for this local change; see `knowledge/decisions/2026-11-05-output-isolation.md`. No historical migration or target permission. |
| `git`, `gh` (HTTPS, token auth) | Clone forks, open PRs. Never merge. | No — standard, see governance/rules.md |
| `Copilot CLI` | Run the interactive terminal agent with hosted models or a local OpenAI-compatible endpoint. | No — approved 2026-10-29, see knowledge/decisions/2026-10-29-terminal-agent-provider.md |
| `ste-translate.sh` | Check a draft against ASD-STE100 style before it goes in a report. | No |
| `tools/connect.sh` | Mode B only: set up connectivity to a user-named sandbox from a config JSON (`k8s-port-forward`, `docker-port`, `ssh-tunnel`, or `direct-url`). Self-heals a dropped tunnel. Does not assume OpenShift — reads the target kind from the config. See `governance/rules.md`, "Authorize all". | No — but scope and synthetic/lab data must be confirmed; the tool requires typing `YES` interactively |
| `tools/get-token.sh` | Mode B only: mint/refresh an OIDC `client_credentials` bearer token for an approved sandbox. Use `--watch` to auto-refresh in the background. | No — but the user must approve the sandbox and the tool requires typing `YES` interactively |
| [AI Token Tracker](https://github.com/example-org/ai-token-tracker), CLI: `tokenwatch` | Record real token counts in `ops/run-log.md`. | No |
| `apps/control-center/generate.mjs` (local HTML dashboard, zero deps, Node built-ins only) | See this agent's own tracked state (runs, knowledge health, governance metrics) without reading three files by hand. See `apps/control-center/README.md`. | No — approved 2026-10-29, see `knowledge/decisions/2026-10-29-control-center-dashboard.md` |
| Any third-party tool, action, or package not listed here | — | Yes — must be accepted in `knowledge/decisions/` first (see governance/rules.md) |

Do not add a row here without the owner's approval in `knowledge/decisions/`.

## Mode B connection and token behavior

`connect.sh up <config.json>` validates the complete selected-kind configuration
before confirmation, state-file creation, or process start. `name` is a
1-64-character filename-safe identifier. `base_url` is required for
`direct-url` and optional for other kinds. It must be an HTTP(S) URL.
Kind-specific required fields and port ranges
are validated up front:

```json
{
  "name": "sample-sandbox",
  "kind": "k8s-port-forward",
  "base_url": "http://127.0.0.1:8080/health",
  "k8s": {
    "cli": "oc",
    "namespace": "sample",
    "service": "sample-api",
    "ports": ["8080:8080"]
  }
}
```

For SSH tunnels, `ssh_opts` is an optional JSON array of individual argument
strings (not a shell command); the tunnel command is invoked with an argument
array. A dropped tunnel is retried at most five times, with a two-second delay.
If `base_url` is set, readiness is checked with bounded HTTP requests and
reported separately from transport and 401/403 authentication failures.
`status` and `down` only act on a worker whose PID, worker marker, and random
run token match the recorded run; an unrelated or reused PID is not signaled.

`get-token.sh` accepts a non-empty `access_token` in a successful HTTP response,
including opaque tokens. A positive numeric `expires_in` is preferred; a JWT
`exp` claim is a fallback. One-shot minting is allowed when no usable lifetime
is present and reports that limitation. `--watch` refuses to write a token
without a usable lifetime. Output files (including existing regular files) are
restricted to owner read/write, reject symbolic links, and are replaced using a
same-directory atomic rename. The HTTP form body is held in a private temporary
file and removed on exit; secrets, response bodies, and token values are not
written to logs.

Fake-only regression checks are documented in `test/tools/README.md`.
