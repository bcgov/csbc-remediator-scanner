"""Approved declarative browser checks for isolated synthetic labs.

The application is untrusted. Playwright routing is defense in depth, not a
firewall: the operator must independently restrict the container's network.
"""
from __future__ import annotations

from urllib.parse import urlsplit
import uuid

from .contracts import ContractError, _identifier, _object, _routes, authorize_request, record_digest
from .executor import RESULT_SCHEMA, _bounded_alarm, _preflight, _target, _timestamp

BROWSER_SCHEMA = "csbc.verification.browser-recipe/v1"


def _short(value, name, limit=256):
    if not isinstance(value, str) or not value or len(value) > limit or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ContractError(f"{name}: invalid text")
    return value


def _check(value, field, probe=False):
    value = _object(value, {"selector", "property", "vulnerable", "not_vulnerable"} if probe else {"selector", "property", "contains"}, field)
    _short(value["selector"], field + ".selector")
    if value["property"] not in ("text", "html", "value"):
        raise ContractError(field + ": invalid property")
    for key in (("vulnerable", "not_vulnerable") if probe else ("contains",)):
        _short(value[key], field + "." + key, 128)
    if probe and value["vulnerable"] == value["not_vulnerable"]:
        raise ContractError(field + ": identical markers")


def validate_recipe(recipe, request, approval):
    recipe = _object(recipe, {"schema", "recipe_ref", "identity_ref", "control", "actions", "probe"}, "recipe")
    if recipe["schema"] != BROWSER_SCHEMA or recipe["recipe_ref"] != request["recipe_ref"]:
        raise ContractError("recipe: invalid schema or reference")
    _identifier(recipe["recipe_ref"], "recipe_ref")
    if recipe["identity_ref"] != "lab-anonymous" or recipe["identity_ref"] != approval["scope"]["identity_ref"]:
        raise ContractError("recipe: unsupported identity")
    control = _object(recipe["control"], {"path", "check"}, "control")
    _routes([control["path"]])
    _check(control["check"], "control.check")
    _check(recipe["probe"], "probe", True)
    actions = recipe["actions"]
    if not isinstance(actions, list) or not 1 <= len(actions) <= 80:
        raise ContractError("recipe.actions: expected one to eighty actions")
    for action in actions:
        if not isinstance(action, dict):
            raise ContractError("action: expected object")
        kind = action.get("type")
        fields = {"goto": {"type", "path"}, "click": {"type", "selector"},
                  "fill": {"type", "selector", "value"}, "select": {"type", "selector", "value"},
                  "check": {"type", "selector"}, "wait_visible": {"type", "selector"},
                  "draw_signature": {"type", "selector"}}
        if not isinstance(kind, str) or kind not in fields:
            raise ContractError("action: unsupported type")
        _object(action, fields[kind], "action")
        if kind == "goto":
            _routes([action["path"]])
            if action["path"] not in approval["scope"]["routes"]:
                raise ContractError("action: route outside scope")
        else:
            _short(action["selector"], "action.selector")
            if "value" in action:
                _short(action["value"], "action.value")
    if "GET" not in approval["scope"]["methods"] or control["path"] not in approval["scope"]["routes"]:
        raise ContractError("control: outside scope")
    return recipe


def _observe(page, check):
    element = page.locator(check["selector"])
    element.wait_for(state="visible")
    if check["property"] == "text":
        return element.inner_text()
    if check["property"] == "html":
        return element.inner_html()
    return element.input_value()


def _fetch_without_redirects(route):
    """Never let the browser or the API client follow a redirect."""
    response = route.fetch(max_redirects=0)
    if 300 <= response.status < 400:
        raise ContractError("browser redirect blocked")
    route.fulfill(response=response)


def execute_browser(request, approval, target, recipe):
    authorize_request(request, approval)
    scope = approval["scope"]
    if record_digest(target) != scope["target_sha256"] or record_digest(recipe) != scope["recipe_sha256"]:
        raise ContractError("target or recipe differs from approved record")
    scheme, host, port = _target(target, request)
    validate_recipe(recipe, request, approval)
    _preflight()
    # IPv6 origins need brackets in a URL; use the approved string verbatim.
    origin = target["origin"].rstrip("/")
    checks = []
    result = {"schema": RESULT_SCHEMA, "run_id": str(uuid.uuid4()), "request_id": request["request_id"],
              "subject": dict(request["subject"]), "phase": request["phase"], "target_ref": request["target_ref"],
              "recipe_ref": request["recipe_ref"], "approval_ref": request["approval_ref"],
              "verifier_ref": request["verifier_ref"], "implementer_ref": request["implementer_ref"],
              "executor": {"name": "synthetic-playwright", "version": "0.1.0", "provider": "none"},
              "target_sha256": scope["target_sha256"], "recipe_sha256": scope["recipe_sha256"],
              "started_at": _timestamp(), "finished_at": None, "status": "inconclusive", "checks": checks,
              "limitations": ["Synthetic lab only; approval and deployed revision require independent verification.",
                              "Browser routing is not network isolation; raw evidence is not recorded; human review is required."]}
    count, violation, action_index = 0, False, None
    try:
        from playwright.sync_api import sync_playwright
        with _bounded_alarm(scope["max_seconds"]), sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
            try:
                context = browser.new_context(service_workers="block", accept_downloads=False)
                context.set_default_timeout(min(scope["max_seconds"] * 1000, 10000))
                def route_request(route):
                    nonlocal count, violation
                    req = route.request
                    try:
                        authorize_request(request, approval)
                        parsed = urlsplit(req.url)
                        actual_port = parsed.port or (443 if parsed.scheme == "https" else 80)
                        allowed = (parsed.scheme == scheme and parsed.hostname == host and actual_port == port
                                   and not parsed.username and not parsed.password and not parsed.fragment
                                   and (parsed.path + ("?" + parsed.query if parsed.query else "")) in scope["routes"] and req.method in scope["methods"]
                                   and req.redirected_from is None and count < scope["max_requests"])
                        if not allowed:
                            raise ContractError("browser request outside scope")
                        count += 1
                        _fetch_without_redirects(route)
                    except Exception:
                        violation = True
                        route.abort()
                context.route("**/*", route_request)
                # WebSockets bypass ordinary HTTP request routing in Chromium.
                def close_socket(ws):
                    nonlocal violation
                    violation = True
                    ws.close()
                context.route_web_socket("**/*", close_socket)
                page = context.new_page()
                page.goto(origin + recipe["control"]["path"], wait_until="domcontentloaded")
                control_ok = recipe["control"]["check"]["contains"] in _observe(page, recipe["control"]["check"])
                checks.append({"kind": "control", "outcome": "passed" if control_ok and not violation else "failed"})
                if control_ok and not violation:
                    for action_index, action in enumerate(recipe["actions"], start=1):
                        authorize_request(request, approval)
                        if action["type"] == "goto":
                            page.goto(origin + action["path"], wait_until="domcontentloaded")
                        else:
                            element = page.locator(action["selector"])
                            kind = action["type"]
                            if kind == "wait_visible": element.wait_for(state="visible")
                            elif kind == "draw_signature":
                                element.wait_for(state="visible")
                                box = element.bounding_box()
                                if not box or box["width"] < 100 or box["height"] < 60:
                                    raise ContractError("signature canvas too small")
                                x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
                                page.mouse.move(x - 40, y - 20)
                                page.mouse.down()
                                page.mouse.move(x, y + 20)
                                page.mouse.move(x + 40, y - 20)
                                page.mouse.up()
                            elif kind == "fill": element.fill(action["value"])
                            elif kind == "select": element.select_option(action["value"])
                            elif kind == "check": element.check()
                            else: element.click()
                        if violation:
                            raise ContractError("browser request outside scope")
                    observed = _observe(page, recipe["probe"])
                    vulnerable = recipe["probe"]["vulnerable"] in observed
                    fixed = recipe["probe"]["not_vulnerable"] in observed
                    outcome = "ambiguous" if vulnerable == fixed or violation else "observed" if vulnerable else "not_observed"
                    checks.append({"kind": "probe", "outcome": outcome})
                    if outcome == "observed": result["status"] = "confirmed"
                    elif outcome == "not_observed": result["status"] = "not_reproduced"
            finally:
                browser.close()
            if violation:
                result["status"] = "inconclusive"
    except Exception:
        # Do not expose page contents, URLs, exception messages or input values.
        detail = {"kind": "execution", "outcome": "incomplete"}
        if action_index is not None:
            detail["action_index"] = action_index
        if violation:
            detail["reason"] = "out_of_scope_request"
        checks.append(detail)
        result["status"] = "inconclusive"
    result["finished_at"] = _timestamp()
    return result
