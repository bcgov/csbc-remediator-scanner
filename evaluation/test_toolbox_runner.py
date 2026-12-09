from pathlib import Path
import sys
import dataclasses
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.toolbox.catalog import Tool  # noqa: E402
from tools.toolbox.errors import RunnerError  # noqa: E402
from tools.toolbox.runner import build_plan, check_plan_is_safe  # noqa: E402
from tools.toolbox.scope import parse_approval  # noqa: E402

SCOPE = parse_approval(__import__("json").loads(
    (ROOT / "test" / "toolbox" / "approval-nmap.json").read_text(encoding="utf-8")))
TOOL = Tool(id="nmap_connect_scan", tier=1, enabled_default=True, loadable=True,
            image_upstream="example/nmap:1", image_digest=None,
            template=("nmap", "-p", "{port_list}", "{target_host}"), deny_list=(),
            required_approvals=(), parser_id=None, parser_status="implemented",
            limits={"max_seconds": 60, "max_output_bytes": 1000})
ARGV = ("nmap", "-p", "8080", "127.0.0.1")
DIGEST = "sha256:" + "a" * 64


class RunnerTests(unittest.TestCase):
    def test_docker_argv_isolation_and_tail(self):  # runner.py:150-166
        docker = list(build_plan(TOOL, SCOPE, ARGV, digest=DIGEST).docker_argv)
        self.assertEqual(docker[:3], ["docker", "run", "--rm"])
        self.assertIn("--read-only", docker)
        self.assertEqual(docker[docker.index("--cap-drop") + 1], "ALL")
        self.assertEqual(docker[docker.index("--network") + 1], "csbc-toolbox-net-lab-run-001")
        self.assertEqual(docker[-4:], ["example/nmap@" + DIGEST, "-p", "8080", "127.0.0.1"])

    def test_workdir_is_in_docker_argv_and_plan_is_safe(self):
        tool = dataclasses.replace(TOOL, workdir="/home/zap", parser_validation="fixture_validated",
                                  limits={**TOOL.limits, "max_ports": 10})
        plan = build_plan(tool, SCOPE, ARGV, digest=DIGEST)
        docker = list(plan.docker_argv)
        self.assertEqual(docker[docker.index("--workdir"):][:2], ["--workdir", "/home/zap"])
        self.assertIs(check_plan_is_safe(plan, scope=SCOPE, digest=DIGEST, tool=tool), plan)


if __name__ == "__main__":
    unittest.main()
