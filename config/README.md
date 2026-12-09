# Configuration examples and root-file responsibilities

The public local-provider example lives here. The private runtime configuration
stays at the repository root because `agentic.py` reads it from that location.

From the WSL repository root, if no private configuration exists:

```sh
cp -n config/agentic.local.example.json .agentic.local.json
```

Set the endpoint and model locally. Do not overwrite an existing configuration
or commit its values. `.gitignore` excludes `.agentic.local.json`.
The current local client reads `baseUrl` and `model`; it does not implement
API-key authentication or tool dispatch. Do not add an API key expecting it to
be sent. Authentication support requires a separate implementation.

## Root files retained intentionally

| File | Why it stays |
|---|---|
| `.agentic.local.json` | Private runtime configuration read by the launcher; ignored and untracked |
| `.gitignore` | Repository-wide Git exclusions; moving it changes rule scope |
| `identity/AGENTS.md` | Assistant instruction discovery and explicit launcher harness input |
| `CONTEXT.md` | Startup routing read by the agent and local harness |
| `README.md` | Human-facing repository entry page; excluded from explicit runtime injection |
| `requirements.txt` | Standard dependency manifest; requests is imported by agentic.py |
| `agentic.py` | User-facing startup command and repository-root resolution |

These files are not accidental duplication. Root placement supports discovery,
runtime paths or standard tooling. This cleanup does not change stage contracts.

`img.png` was a screenshot of earlier agent instructions, not runtime input or an
Archify diagram. The screenshot is not included in this repository.
Do not use the screenshot as current instructions.
