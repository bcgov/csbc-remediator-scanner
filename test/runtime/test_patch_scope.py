import subprocess
import tempfile
import unittest
from pathlib import Path

from runtime import remediation_pr as pr
from runtime.contracts import RuntimeFault

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]


def git(cwd, *args):
    return subprocess.run([*GIT, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class PatchScopeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        git(self.dir, "init", "-q")
        for name in ("app/a.txt", "other/b.txt"):
            f = Path(self.dir, name)
            f.parent.mkdir(exist_ok=True)
            f.write_text("one\ntwo\nthree\n")
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "init")

    def tearDown(self):
        self.tmp.cleanup()

    def refused(self, patch):
        with self.assertRaises(RuntimeFault) as ctx:
            pr.apply_patch(self.dir, patch, "app", 50)
        self.assertEqual(ctx.exception.code, "remediation_refused")
        self.assertEqual(git(self.dir, "status", "--porcelain"), "")

    def test_in_scope_patch_applies_and_stages_only_path(self):
        patch = "diff --git a/app/a.txt b/app/a.txt\n--- a/app/a.txt\n+++ b/app/a.txt\n@@ -1,3 +1,3 @@\n one\n-two\n+2\n three\n"
        pr.apply_patch(self.dir, patch, "app", 50)
        self.assertEqual(Path(self.dir, "app/a.txt").read_text(), "one\n2\nthree\n")
        pr.assert_scoped(self.dir, "app")

    def test_rename_out_of_scope_refused(self):
        self.refused("diff --git a/other/b.txt b/app/b2.txt\nsimilarity index 100%\nrename from other/b.txt\nrename to app/b2.txt\n")

    def test_copy_refused(self):
        self.refused("diff --git a/app/a.txt b/app/c.txt\nsimilarity index 100%\ncopy from app/a.txt\ncopy to app/c.txt\n")

    def test_out_of_scope_old_path_refused(self):
        self.refused("diff --git a/other/b.txt b/app/b.txt\n--- a/other/b.txt\n+++ b/app/b.txt\n@@ -1,3 +1,3 @@\n one\n-two\n+2\n three\n")

    def test_symlink_refused(self):
        self.refused("diff --git a/app/l b/app/l\nnew file mode 120000\n--- /dev/null\n+++ b/app/l\n@@ -0,0 +1 @@\n+../other/b.txt\n")

    def test_assert_scoped_catches_outside_change(self):
        Path(self.dir, "other/b.txt").write_text("changed\n")
        with self.assertRaises(RuntimeFault):
            pr.assert_scoped(self.dir, "app")

    def test_assert_scoped_catches_staged_rename(self):
        git(self.dir, "mv", "other/b.txt", "app/b2.txt")
        with self.assertRaises(RuntimeFault):
            pr.assert_scoped(self.dir, "app")


if __name__ == "__main__":
    unittest.main()
