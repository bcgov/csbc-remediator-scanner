"""Verify a source or dependency candidate by re-reading the repository at one pinned commit.

No network, no shell: `git show <commit>:<path>` through a fixed argv. The approved scope pins the
commit, so a moved branch cannot change what is read. A line is confirmed when file:line still holds
the finding (and the required `contains` text); a dependency is confirmed when a manifest or lockfile
names the package within a few lines of the version."""

import json
import re
import subprocess

from tools.toolbox import mounts
from .capability_base import VERIFY_TOOL, _host_key_for
from .contracts import RuntimeFault

PATH = re.compile(r"[A-Za-z0-9._/@+-]{1,200}\Z")
NAME = re.compile(r"[A-Za-z0-9._@/+-]{1,100}\Z")
MANIFESTS = re.compile(r"(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|packages\.lock\.json|.*\.csproj|requirements.*\.txt)\Z")
WINDOW = 4


def _root(app_id):
    """The repository of the app's approved source scope; no scope, no read."""
    try:
        return mounts.source_path(app_id)
    except (mounts.SourceScopeError, TypeError):
        raise RuntimeFault("This app has no approved source scope.", "invalid_agent_decision") from None


def _git(root, *args):
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=30, shell=False)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeFault("The source repository cannot be read.", "verify_unavailable") from None
    return done.stdout if done.returncode == 0 else None


def is_source(payload):
    recipe = (payload or {}).get("recipe")
    return isinstance(recipe, dict) and isinstance(recipe.get("source"), dict)


def scope(task, payload):
    source, refused = payload["recipe"]["source"], RuntimeFault("The proposed source check was refused.", "invalid_agent_decision")
    kind = source.get("kind")
    ok = (kind == "line" and isinstance(source.get("path"), str) and PATH.match(source["path"]) and ".." not in source["path"]
          and type(source.get("line")) is int and source["line"] > 0 and isinstance(source.get("contains"), str)
          and 1 <= len(source["contains"].strip()) <= 200)  # a line existing proves nothing: the vulnerable text is required
    ok = ok or (kind == "dependency" and all(isinstance(source.get(k), str) and NAME.match(source[k]) for k in ("package", "version")))
    app_id = task.get("app")
    root = _root(app_id)
    commit = (_git(root, "rev-parse", "HEAD") or "").strip()
    if not ok or not re.fullmatch(r"[0-9a-f]{40}", commit) or not isinstance(payload.get("tags"), dict):
        raise refused
    return {"schema_version": 1, "run_id": f"csbc-{VERIFY_TOOL}-{task['id']}-src", "tool": VERIFY_TOOL, "source": source,
            "source_app": app_id, "commit": commit, "tags": payload["tags"], "route": "n/a", "method": "n/a",
            "target": {"repo": "pinned commit"},
            "data_class": "internal", "identity_ref": "none", "limits": {"max_seconds": 30}}


def _token(text):
    """The text as a whole token, so version 1.2 does not match 1.2.3 and a package name not its prefix."""
    return re.compile(r"(?<![A-Za-z0-9._@/+-])" + re.escape(text) + r"(?![A-Za-z0-9_@/+-]|\.[A-Za-z0-9])")


def _check(root, source, commit):
    if source["kind"] == "line":
        text = _git(root, "show", f"{commit}:{source['path']}")
        lines = (text or "").splitlines()
        held = text is not None and source["line"] <= len(lines) and bool(source.get("contains", "").strip()) and source["contains"] in lines[source["line"] - 1]
        return ("confirmed" if held else "not_reproduced"), f"{source['path']}:{source['line']} {'holds' if held else 'does not hold'} the finding"
    for name in (_git(root, "ls-tree", "-r", "--name-only", commit) or "").splitlines():
        if MANIFESTS.match(name.rsplit("/", 1)[-1]):
            lines = (_git(root, "show", f"{commit}:{name}") or "").splitlines()
            for i, line in enumerate(lines):
                if _token(source["package"]).search(line) and _token(source["version"]).search(" ".join(lines[i:i + WINDOW])):
                    return "confirmed", f"{source['package']}@{source['version']} found in {name}:{i + 1}"
    return "not_reproduced", f"{source['package']}@{source['version']} not found in any manifest at the commit"


def execute(task):
    scope_ = (task.get("approval") or {}).get("scope") or {}
    status, check = _check(_root(scope_.get("source_app")), scope_["source"], scope_["commit"])
    tags = scope_.get("tags") or {}
    return {"phase": "verification", "summary": f"Source verification {status} for {tags.get('vulnclass')}/{tags.get('severity')}",
            "verdict": status, "confidence": "confirmed" if status == "confirmed" else None,
            "assets": [{"key": _host_key_for(VERIFY_TOOL, task), "kind": "host", "label": "Verified source at pinned commit"}],
            "evidence": json.dumps({"tags": tags, "garage": {"status": status, "confidence": "confirmed" if status == "confirmed" else None,
                                    "recipe_ref": "source", "run_id": scope_.get("run_id"), "checks": [check]},
                                    "commit": scope_["commit"], "traffic": []}, sort_keys=True)}
