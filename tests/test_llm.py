"""
tests/test_llm.py — 로컬 모델(Ollama) 호출 부분 확인. 실제 모델은 부르지 않고 응답을 흉내 낸다

실행:  python -m unittest discover -s tests
"""
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import llm  # noqa: E402

TOOLS = [{"name": "f", "description": "d", "parameters": {"type": "object", "properties": {}}}]


class OllamaTest(unittest.TestCase):
    def run_with(self, message, func, done_reason="stop"):
        """Ollama가 message를 돌려준다고 치고 func()를 실행한다. 반환값: (결과, 보낸 요청 body)"""
        reply = io.BytesIO(json.dumps({"message": message, "done_reason": done_reason}).encode("utf-8"))
        with mock.patch.object(llm, "PROVIDER", "ollama"), mock.patch.object(llm, "MODEL", "m"), \
                mock.patch("urllib.request.urlopen", return_value=reply) as urlopen:
            result = func()
        return result, json.loads(urlopen.call_args[0][0].data)

    def test_chat(self):
        result, body = self.run_with({"content": "hello"}, lambda: llm.chat("sys", "user"))
        self.assertEqual(result, "hello")
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])
        self.assertNotIn("tools", body)
        self.assertFalse(body["truncate"])

    def test_call_function(self):
        message = {"content": "", "tool_calls": [{"function": {"name": "f", "arguments": {"x": 1}}}]}
        result, body = self.run_with(message, lambda: llm.call_function("sys", "user", TOOLS))
        self.assertEqual(result, {"name": "f", "args": {"x": 1}})
        self.assertEqual(body["tools"][0]["function"], TOOLS[0])

    def test_no_function_call_is_error(self):
        with self.assertRaises(ValueError):
            self.run_with({"content": "t = 8.5 mm"}, lambda: llm.call_function("sys", "user", TOOLS))

    def test_cut_off_output_is_error(self):
        with self.assertRaisesRegex(RuntimeError, "cut off"):
            self.run_with({"content": "half an ans"}, lambda: llm.chat("sys", "user"), done_reason="length")

    def test_http_error_message(self):
        error = urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(b'{"error":"too long"}'))
        with mock.patch.object(llm, "PROVIDER", "ollama"), mock.patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "too long"):
                llm.chat("sys", "user")


if __name__ == "__main__":
    unittest.main()
