from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from verification.cli import main
from verification.executor import RESULT_SCHEMA


class VerificationCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs = {}
        for name in ("request", "approval", "target", "recipe"):
            path = self.root / f"{name}.json"
            path.write_text("{}", encoding="utf-8")
            self.inputs[name] = path

    def invoke(self):
        args = ["verify"]
        for name, path in self.inputs.items():
            args.extend((f"--{name}", str(path)))
        args.extend(("--output-dir", str(self.root)))
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = main(args)
        return code, output.getvalue(), errors.getvalue()

    def test_completed_runs_persist_unique_private_results(self):
        run_ids = ("00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002")
        results = [{"schema": RESULT_SCHEMA, "run_id": run_id, "status": "confirmed"} for run_id in run_ids]
        with patch("verification.cli.execute", side_effect=results):
            for expected in run_ids:
                code, output, _ = self.invoke()
                self.assertEqual(code, 0)
                summary = json.loads(output)
                self.assertEqual(summary["run_id"], expected)
                path = Path(summary["result_path"])
                self.assertEqual(json.loads(path.read_text())["status"], "confirmed")
                self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertEqual(len(list(self.root.glob("*/result.json"))), 2)

    def test_invalid_input_is_blocked_without_echoing_untrusted_values(self):
        self.inputs["request"].write_text('{"secret":"SECRET-DO-NOT-ECHO", "secret":"duplicate"}', encoding="utf-8")
        code, output, errors = self.invoke()
        self.assertEqual(code, 3)
        summary = json.loads(output)
        self.assertEqual(summary["status"], "blocked")
        result = Path(summary["result_path"]).read_text()
        self.assertNotIn("SECRET-DO-NOT-ECHO", output + errors + result)

    def test_inconclusive_is_not_success_exit(self):
        result = {"schema": RESULT_SCHEMA, "run_id": "00000000-0000-4000-8000-000000000003", "status": "inconclusive"}
        with patch("verification.cli.execute", return_value=result):
            code, output, _ = self.invoke()
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output)["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
