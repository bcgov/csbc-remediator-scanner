"""scan_tool: every catalog tool mode builds a scope the toolbox accepts and a safe docker plan; source
verification re-reads the pinned commit."""

import io
import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from runtime import capabilities, source_verify
from runtime.capability_scan_scope import _approval_document
from runtime.capability_scan_toolbox import _write_private_approval
from runtime.capability_scan_tools import LOCAL_TOOLS, WEB_TOOLS, _extra_args, tool_scope
from runtime.contracts import RuntimeFault
from runtime.method_catalog import scan_modes
from tools.toolbox import cli

APP = "oc-example-service"
MODES = sorted((name, m["tool"]) for name, m in scan_modes().items() if m["tool"] in WEB_TOOLS + LOCAL_TOOLS)


def catalog_enabled():
    doc = json.loads(Path("config/tools.json").read_text())
    for tool in doc["tools"]:
        tool["enabled_default"] = True
    path = Path(tempfile.mkdtemp()) / "tools.json"
    path.write_text(json.dumps(doc))
    return path


class ScanToolPlans(unittest.TestCase):
    def dry_run(self, mode, tool):
        task = {"id": "T-20261204-abcdef12", "app": APP, "target": {}, "mode": mode}
        scope = tool_scope(task, APP)
        task["approval"] = {"decided_by": "me", "decided_at": time.time(), "scope": scope}
        document = _approval_document(scope, task)
        path = _write_private_approval(json.dumps(document))
        out = io.StringIO()
        where = ["--oc-tunnel", APP] if "oc_tunnel" in document else []
        code = cli.main(["run", tool, "--approval", path, "--out", tempfile.mkdtemp(), "--dry-run", *where,
                         *_extra_args(task, tool)], stdout=out, stderr=io.StringIO(), catalog_path=catalog_enabled())
        self.assertEqual(code, 0)
        return json.loads(out.getvalue())["docker_argv"]

    def test_each_tool_mode_builds_a_safe_plan(self):
        self.assertEqual({t for _, t in MODES}, set(WEB_TOOLS + LOCAL_TOOLS))
        for mode, tool in MODES:
            argv = self.dry_run(mode, tool)
            self.assertEqual(any("openapi_url" in a or "swagger" in a for a in argv), tool == "schemathesis_openapi", mode)
            self.assertEqual("OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY=/osv-db" in argv, tool == "osv_scanner_src", mode)

    def test_tool_modes_only_through_scan_tool(self):
        with self.assertRaises(RuntimeFault):
            tool_scope({"id": "t", "app": APP, "target": {}, "mode": "nmap_web"}, APP)
        with self.assertRaises(RuntimeFault):
            capabilities.approval_scope("scan_zap", {"id": "t", "app": APP, "target": {}}, {"mode": "semgrep_example_src"})


class SourceVerify(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        (self.repo / "a.cs").write_text("ok\nvar q = \"select \" + id;\n")
        (self.repo / "packages.lock.json").write_text('"lodash": {\n "resolved": "4.17.20"\n}\n')
        for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", "-C", str(self.repo), *cmd], check=True)

    def verdict(self, source):
        task = {"id": "t1", "app": APP, "target": {}, "approval": None}
        with mock.patch.object(source_verify.mounts, "source_path", return_value=self.repo):
            scope = source_verify.scope(task, {"recipe": {"source": source}, "tags": {"vulnclass": "x", "severity": "low"}})
            task["approval"] = {"decided_by": "me", "decided_at": 0, "scope": scope}
            return source_verify.execute(task)["verdict"]

    def test_line_and_dependency_checks(self):
        self.assertEqual(self.verdict({"kind": "line", "path": "a.cs", "line": 2, "contains": "select"}), "confirmed")
        self.assertEqual(self.verdict({"kind": "line", "path": "a.cs", "line": 1, "contains": "select"}), "not_reproduced")
        self.assertEqual(self.verdict({"kind": "dependency", "package": "lodash", "version": "4.17.20"}), "confirmed")
        self.assertEqual(self.verdict({"kind": "dependency", "package": "lodash", "version": "9.9.9"}), "not_reproduced")


    def test_app_without_source_scope_is_refused(self):
        task = {"id": "t1", "app": "synthetic-lab", "target": {}, "approval": None}
        with self.assertRaises(RuntimeFault):
            source_verify.scope(task, {"recipe": {"source": {"kind": "dependency", "package": "a", "version": "1"}},
                                       "tags": {}})
        with self.assertRaises(RuntimeFault):
            tool_scope({"id": "t", "app": "synthetic-lab", "target": {}, "mode": "semgrep_example_src"}, "csbc-lab-synthetic")


if __name__ == "__main__":
    unittest.main()
