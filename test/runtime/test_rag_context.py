import unittest

from runtime import rag_context


class RagContextTest(unittest.TestCase):
    def test_citations_are_bounded_and_failures_are_text(self):
        text, message = rag_context.citations("finding CWE-79 reflected XSS")
        self.assertLessEqual(len(text), rag_context.BUDGET)
        self.assertTrue(text == "" or "Reference citations" in text)
        self.assertEqual(rag_context.citations("")[0], "")


if __name__ == "__main__":
    unittest.main()
