# Patterns observed

Early observations of the agent across runs. A pattern is listed here only when it recurs; each entry points to its evidence. Details may change as more runs complete.

| Pattern | Evidence | Status |
|---|---|---|
| Configuration and hosting review was not covered (headers, HSTS, CSP, CORS, `firebase.json`) | `runs/2026-11-02-stage00-pilot/` R1, R2 | Stage 00 updated; to re-run |
| Sensitive data in logs was not reviewed | `runs/2026-11-02-stage00-pilot/` R1, R2 | Stage 00 updated; to re-run |
| Client-side trust findings were left inconclusive because the backend is out of scope | `runs/2026-11-02-stage00-pilot/` R1, R2 | Open; owner decision |
| Stage outputs overwrote each other across runs | `runs/2026-11-02-stage00-pilot/` | Instruction change in stages 00/01; later-stage paths still need alignment; rerun pending |
| `discovered/` folder could not be created | `runs/2026-11-02-stage00-pilot/` | Stage 00 requests directory creation; restricted-tool setup and rerun still pending |

An instruction change is not a demonstrated fix. These are harness observations,
not application findings. No readiness or pass claim follows from this table.
