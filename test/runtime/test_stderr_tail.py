import unittest

from tools.toolbox.stderr_tail import LINES, redacted_tail


class StderrTailTest(unittest.TestCase):
    def test_keeps_last_lines_and_redacts(self):
        raw = "\n".join(f"line {i}" for i in range(100)) + "\nAuthorization: Bearer abc.def\npassword=hunter2"
        tail = redacted_tail(raw.encode(), 3).splitlines()
        self.assertEqual(len(tail), LINES)
        self.assertEqual(tail[-2:], ["Authorization: [redacted]", "password=[redacted]"])

    def test_empty_on_success(self):
        self.assertEqual(redacted_tail(b"warn", 0), "")


if __name__ == "__main__":
    unittest.main()
