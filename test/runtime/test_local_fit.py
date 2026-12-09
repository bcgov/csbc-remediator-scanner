"""Unit test for runtime/local_fit.py: the local planner prompt fits the model context or is refused."""

import json
import os
import unittest
from unittest import mock

from runtime import local_fit, local_model
from runtime.contracts import RuntimeFault


def big_prompt(count):
    nodes = [{"kind": "intent", "payload": {}}, {"kind": "intent", "payload": {}}]
    nodes += [{"kind": "result", "task_id": "t", "payload": {"text": "x" * 2000}} for _ in range(count)]
    graph = {"anchors": [], "assets": {"edges": []}, "exploration": {"nodes": nodes, "edges": []}}
    return "Instructions." + local_fit.MARK + json.dumps({"graph": graph}) + "\nEnd."


class LocalFitTests(unittest.TestCase):
    def test_fit_refuse_and_max_tokens(self):
        prompt = big_prompt(40)
        fitted = local_fit.fit(prompt, 16384)
        self.assertLess(local_fit.tokens(fitted), 16384 - local_fit.max_tokens())
        self.assertIn(local_fit.NOTE, fitted)
        with self.assertRaises(RuntimeFault) as caught:
            local_fit.fit("y" * 40000, 4096)
        self.assertEqual(caught.exception.code, "context_too_large")
        reply = mock.Mock(status=200, isclosed=lambda: True)
        reply.read.side_effect = [json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode(), b""]
        env = {"CSBC_LLM_URL": "http://127.0.0.1:1/v1", "CSBC_LLM_MODEL": "m", "CSBC_LLM_MAX_TOKENS": "512"}
        with mock.patch.dict(os.environ, env), mock.patch.object(local_fit, "context_length", return_value=16384), \
                mock.patch("http.client.HTTPConnection") as connection:
            connection.return_value.getresponse.return_value = reply
            self.assertEqual(local_model.ask_http("hi"), "{}")
        body = json.loads(connection.return_value.request.call_args.args[2])
        self.assertEqual(body["max_tokens"], 512)


if __name__ == "__main__":
    unittest.main()
