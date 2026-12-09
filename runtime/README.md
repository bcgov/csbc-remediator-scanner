# CSBC runtime

This is a small agentic core. It runs on WSL or Linux with the Python standard
library only. It is not a live application scanner and does not replace the launcher.

## Five layers

| Layer | Place | Role |
|-------|-------|------|
| Identity | `identity/AGENTS.md` | Who the agent is and its rules |
| Capabilities | `tools/` | What the agent can do |
| Workflow | `pipeline/`, `CONTEXT.md` | The stages, in order |
| Knowledge | `knowledge/` | Reviewed facts and decisions |
| Governance | `governance/` | Limits, approval, and audit |

## Two engines

- `tools/engine.py` is the bounded kernel. It checks that a capability and
  stage are registered, runs the hooks, and writes a run record for each call.
- `runtime/engine.py` is the event loop. It claims a task, asks the planner for
  one decision, claims one intent, calls the kernel, and writes the result back.
  A heartbeat watchdog expires a stalled worker. Ambiguous work is never replayed.

## Two graphs

`runtime/store.py` keeps both graphs in one SQLite file.

- The asset graph holds the things found: application, service, endpoint.
  Assets are shared inside one application.
- The exploration graph holds the work of one task: `begin`, `goal`, `intent`,
  `fact`, `finding`, `hint`, and `digest` nodes, joined by closed relations.
- Anchors link the two graphs. An asset is covered when a completed intent of the
  task is anchored to it. The planner plans uncovered assets first.

## Planner

A task has one planner.

- `demo` is a transparent rule, not an LLM. It is the default and needs nothing.
- `copilot` runs the GitHub Copilot CLI once for each decision, with no shell,
  a 60 second limit, 64 KiB of output, only `PATH` and `HOME` in its environment,
  and the write and shell tools denied. The task goal and graph leave the machine,
  so it needs `--consent-copilot`. The consent is recorded as an event.

The planner output is data. The Engine accepts exactly one JSON decision,
`{"action":"dispatch","tool":...}` or `{"action":"finish"}`, for a registered tool.
Anything else stops the task as blocked. There is no retry. The planner never
issues a verdict and cannot finish a task that has no measured evaluation.

## Run it

From the repository root:

```sh
python3 -m runtime run --goal "Check the fixture" [--planner demo|copilot] \
    [--consent-copilot] [--fixture NAME] [--lab-container NAME] [--data-dir DIR]
python3 -m runtime show --data-dir DIR [--task ID]
```

`run` creates a task, runs it to the end, and prints the result, a text tree of
the exploration graph, the assets with coverage, and the path of the SQLite file.
`show` prints the same for a stored task (the newest one without `--task`).
The default data directory is `ops/runtime`. The fixtures are
`access-control-gap`, `access-control-fixed`, and `insufficient-evidence`.

## Capabilities

`runtime/capabilities.py` is a small registry; `engine.py` and `store.py` look up a
tool there instead of hardcoding its name. `observe_fixture` and `evaluate_fixture`
wrap `fixtures.py` unchanged. `scan_nmap` and `scan_zap` call the toolbox library
directly (never a subprocess) to run `nmap_connect_scan` or `zap_baseline` against
the synthetic lab, and need `--lab-container NAME` (or `--target`'s equivalent on a
task) plus a toolbox approval decision and an accepted image for that tool. A task
either has a target and uses the two scan tools, or has none and uses the two
fixture tools; it cannot mix them. A scan result is always a `candidate`, never a
confirmed finding, until a later verification step (not part of this runtime) checks it.

## Record a proxy session

```sh
python3 -m runtime record-proxy --lab-container NAME [--port N] [--max-seconds N] [--data-dir DIR]
```

Starts `tools/toolbox/proxy.py`'s `RecordingProxy` and prints the bound port and the path
of the recorded JSONL file, then blocks until `--max-seconds` elapses (600 by default) or
SIGINT/Ctrl-C, and prints how many exchanges were recorded before exiting. `--lab-container`
only labels the private output folder under `--data-dir/record-proxy/`; it never changes the
target. The proxy is HTTP-only (no TLS/MITM), its target is always the pinned synthetic lab
host and port (`LAB_HOST`/`LAB_PORT` from `capabilities.py`), never an operator-supplied one,
and what it records is exchange metadata and hashes, not raw request/response bodies.

## Limits

- Synthetic fixtures only by default. No request is sent to any target unless a
  task names a synthetic lab container, and that run stays inside the toolbox's
  own internal-lab sandbox.
- Only the `00_discover` context is enabled. No component moves a task to another stage.
- Runtime records are not reviewed Knowledge. A fixture verdict is not a result
  about an application, a scan candidate is not a finding, and task completion
  is not owner acceptance.
