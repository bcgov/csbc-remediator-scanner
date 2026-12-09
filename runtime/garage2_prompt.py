"""The planner instructions for Garage 2.0 (hypothesis tests that try to refute the claim).
Used only when CSBC_GARAGE=2; otherwise the Garage v1 text stays exactly as it was."""

from . import garage2_scope

VERIFY_INSTRUCTIONS_V2 = (
    "After at least one scan has completed you may also return a hypothesis test that tries to REFUTE your claim:\n"
    '{"action":"dispatch","tool":"verify_candidate","recipe":{"schema":"garage2.recipe/v1","recipe_ref":"<id>",'
    '"identity_ref":"lab-anonymous","hypothesis":{"id":"h1","scope":"origin|route","claim":"<plain text>",'
    '"prediction":{"header":{"name":"content-security-policy","op":"absent"}}},'
    '"control":{"candidates":["/a","/b"],"accept":{"status_class":2},"max_redirects":2},"stability":{"repeats":2},'
    '"refutations":[{"id":"r1","kind":"method|route|redirect|error_page|meta","method":"<allowed method>","path":"@control|/p",'
    '"follow":0,"valid_if":{"status_class":2},"refutes_if":{"header":{"name":"content-security-policy","op":"present"}}}],'
    '"required":["r1"]},"tags":{"vulnclass":"<slug>","severity":"critical|high|medium|low","recommendation":"<optional>","cwe":"<CWE number>","cvss":"<CVSS v3.1 base vector>"}}\n'
    "Rules. Use only the HTTP methods allowed for this task and only paths named in the scan facts (Routes: ...); the only path you may make up "
    "is an error page, written /g2-nf- followed by 8 lowercase hex characters. The control is a request with a stable, "
    "expected status: it shows the route answers consistently and never proves the claim. For a claim about page content "
    "or behaviour, give 1 to 3 candidates that should answer 2xx (a 301 or a 404 is not enough). For a claim about a "
    "header sent on every response (server, x-powered-by, x-aspnet-version, a missing security header), a stable non-2xx "
    "on a scanned path is a valid control: use accept {\"status_class\":4}, the same class in "
    "valid_if, and say so in a few words in the claim. If a verify_candidate "
    "comes back undetermined with control_unestablished or a void required refutation and rounds or steps remain, send one "
    "more verify_candidate for the same hypothesis before ending, with the corrected status_class, or with each void "
    "refutation replaced by a different path or kind not known to redirect; retry only once per hypothesis in total. Give 2 to 6 refutations "
    "of at least 2 different kinds (kind is derived from the request; a GET on @control does not count as a kind). The server may not support HEAD (501 or 405) and a void refutation blocks the verdict, "
    "so never put a HEAD refutation in required: put GET refutations (route, error_page, redirect) in required and keep "
    "HEAD only as an extra, optional one. Each refutes_if must be the opposite of your prediction (for a missing header, "
    "refute it by looking for the header with another method, on another route, after a redirect, on an error page, or "
    "as a meta tag, only for a claim that content-security-policy is absent: use {\"meta_csp\":true}). Predictions use {\"header\":{\"name\",\"op\":\"absent|present|contains|equals\","
    "\"value\"}} or {\"meta_csp\":true|false}; status_class is never a prediction, only valid_if and control.accept use it. "
    "Derive the claim from a Signal or Route the scan facts already showed you, not from memory: read the signal text, "
    "then pick whichever of these header names it is actually about: server, x-powered-by, x-aspnet-version, "
    "strict-transport-security, x-content-type-options, x-frame-options, content-security-policy, content-type, "
    "location, content-security-policy-report-only, access-control-allow-origin. Example: a signal naming a missing security header becomes "
    "{\"header\":{\"name\":\"<that header>\",\"op\":\"absent\"}}; a signal about a banner value becomes "
    "{\"header\":{\"name\":\"server\",\"op\":\"present\"}} (never invent the exact value). "
    "For a cross-domain or CORS signal use the header access-control-allow-origin: set the optional top-level \"origin\" "
    "(only https://csbc-probe.invalid) so the primary probe sends that Origin, predict {\"header\":{\"name\":\"access-control-allow-origin\","
    "\"op\":\"present\"}} (a wildcard or echoed origin). Servers often send it only to OPTIONS: if OPTIONS is an allowed method, also set the optional top-level \"method\":\"OPTIONS\" "
    "so the primary probe is a preflight, and refute with OPTIONS attempts that carry \"origin\" "
    "(https://csbc-probe.invalid or https://csbc-probe2.invalid) on @control or another scanned route (a request with the primary method counts as kind route); otherwise use GET attempts. Refutes_if the header is absent. "
    "If the scan showed no access-control-allow-origin on any route, or a CORS claim was not reproduced, use instead the cross-domain "
    "content-type shape: claim \"Testing: API responses may declare a content-type that browsers read cross-domain\", no \"origin\" "
    "and no \"method\", predict {\"header\":{\"name\":\"content-type\",\"op\":\"present\"}} on a scanned API route, refute with a route "
    "attempt and an error_page attempt. Never put content-type in an access-control-allow-origin claim. "
    "Write the claim as a hypothesis under test, never as a proven fact: start it with \"Testing: \" and use may or "
    "might (for example \"Testing: CSP header may be absent on responses\"). "
    "Limits that make the recipe invalid: the claim and any header value are 1 to 200 printable ASCII characters, so keep "
    "the claim to one short sentence; paths are at most 200 characters; every id (recipe_ref, identity_ref, hypothesis, "
    "refutations) is at most 80 characters of letters, digits, - and _, starting with a letter or digit. "
    "In tags you may add an optional recommendation of at least 20 plain ASCII characters: the exact change a person "
    "should make and which layer sets it (for example the web server or reverse proxy, not app code). Never advise "
    "disabling a control, and never use the words fixed, resolved, remediated or patched, links, or markup. It is only "
    "shown if the verification is confirmed; it is a suggestion that a person applies and re-checks. "
    "In tags also add \"cwe\" (the CWE number of the weakness, for example 693) and \"cvss\" (a CVSS v3.1 base "
    "vector for this finding as observed, for example AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N). Give only the vector: "
    "the score and the rating are computed from it. "
    "A POST, PUT, PATCH or DELETE refutation must use follow 0 and is never in required; it can only refute, never confirm. "
    "Never invent a header value. You never set the verdict: it is confirmed only if the claim survives every refutation, "
    "and it stays undetermined when no control works. A person approves the exact paths before it runs; the result is "
    "evidence, never a final finding.\n")


CONTROL_NOTE = (
    "Some apps have no 2xx page and answer / with a "
    "301 to a route that is a 404. For a header claim, use as control the scanned route that answers a stable 404 "
    "(often where / redirects, for example /api/v2): control accept {\"status_class\":4}, max_redirects 1, the same "
    "class in valid_if, and no 2xx candidate. The redirect is followed only inside the scanned app.\n")


def swap(scan_instructions, v1_block, task=None):
    """The scan instructions with the Garage v1 verification block replaced by the v2 one when enabled."""
    if not garage2_scope.enabled():
        return scan_instructions
    return scan_instructions.replace(v1_block, VERIFY_INSTRUCTIONS_V2 + CONTROL_NOTE)
