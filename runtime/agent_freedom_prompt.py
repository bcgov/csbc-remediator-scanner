"""One paragraph that tells the planner it is free: it may choose a scan mode and HTTP
methods from the catalog, and build its own path with custom_path. The method and mode names
come from config/tools.json at prompt-build time, so the prompt never hard-codes a fixed list.
A missing catalog key drops only its sentence; nothing else changes."""
from . import agent_investigate_prompt, method_catalog

TOOL_WHY = ('Modes of nuclei, schemathesis, trivy, semgrep, gitleaks or osv run as {"tool":"scan_tool","mode":"<name>"}: '
            "nuclei = known exposures/CVEs on the target; schemathesis = fuzz the OpenAPI spec (apps with openapi_path); "
            "trivy_image/trivy_fs/osv = dependency CVEs; semgrep = code flaws; gitleaks = committed secrets. "
            'Verify a source or dependency candidate with verify_candidate whose recipe is {"source":{"kind":"line",'
            '"path":"<file>","line":<n>,"contains":"<text>"}} or {"source":{"kind":"dependency","package":"<name>","version":"<v>"}}.')


def text(task=None):
    """The freedom paragraph for the scan/verify prompt, built from the current catalog."""
    lines = ["You choose how to work within the approved scope; the human already authorized this task."]
    try:
        catalog = method_catalog.scan_modes()
        modes = [f"{name} ({catalog[name]['tool']}, {'active' if catalog[name].get('profile') == 'active' else 'passive'})"
                 for name in sorted(catalog)]
    except Exception:
        modes = []
    if modes:
        lines.append("Pick a scan mode by name from: " + ", ".join(modes) + ".")
        lines.append(TOOL_WHY)
    try:
        methods = method_catalog.http_methods()
    except Exception:
        methods = []
    if methods:
        lines.append('Decision key "methods":[...] picks HTTP methods from the catalog: ' + ", ".join(methods) + ".")
    lines.append('To a scan dispatch you may add "mode":"<name>" and "route":"/path" to point the '
                 "scan at a specific path you want discovered. The spider only follows links, so for "
                 "an API with no linked index (e.g. a meta/info, health or versioned route) name the "
                 "route yourself; the scan then observes it so a later verify_candidate may use it. "
                 "Any candidate_routes in the task data are knowledge-layer guidance, not a "
                 "prescription: each has a path and an optional note (e.g. which path returns 2xx, "
                 "the best control). Consider them, but you decide which path (if any) to scan.")
    lines.append("If the task data has deployment_context, seed hypotheses from it (each citing its source file or section): "
                 "registered paths reachable without auth (/debug-ui, /swagger, /hangfire) and /api/* with and without the lab login, "
                 "end-of-life runtimes, dependency CVEs. Turn each into one concrete check on the lab target (custom_path GET without login; Server/version headers for runtimes) and set origin plus based_on to its context source, e.g. 'CONTEXT.md §internet-reachable'. Verify every hypothesis; nothing is confirmed without verification evidence. "
                 "A dependency or runtime finding that no probe confirmed on the lab target is labelled "
                 "'from deployment context (not verified by probe)'. Give each finding one CWE and one CVSS vector; one issue is one finding.")
    lines.append('When the app allows active scanning (active_scan ON), dispatch ZAP with "mode":"zap_full_active". '
                 'For an app with an OpenAPI spec the Engine runs zap_full_active on route "/" (the spec feeds all API routes).')
    lines.append('When no catalog tool fits, use custom_path (build your own path): add "why":"<reason>" to a '
                 'verify_candidate decision. To a scan dispatch you may add an optional short "why":"<reason>" '
                 "(plain text, 1 to 300 characters; longer or empty is refused) saying why you chose that tool and mode. "
                 "Synthetic data only; stay inside the task budgets.")
    return " ".join(lines) + "\n" + agent_investigate_prompt.text()
