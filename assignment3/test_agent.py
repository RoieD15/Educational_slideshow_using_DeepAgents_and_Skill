"""Integration tests only. Synthetic model responses never enter submission/."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from langchain_openai import ChatOpenAI

import agent
from contract import ROOT, SKILL, read, write
from examples import check_examples


class AgentTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)

    def new_run(self):
        with patch.object(agent, "WORK", self.temp):
            return agent.Run("isolated unit test")

    def test_local_examples(self):
        self.assertEqual(check_examples()["direct"], "Python")

    def test_unread_skill_blocks_writing(self):
        run = self.new_run()
        with self.assertRaisesRegex(ValueError, "Read skill"):
            run.put([{}])
        self.assertFalse(run.path.exists())

    def test_automatic_repair_ceiling(self):
        run = self.new_run()
        run.skill_read = True
        data = read(ROOT / "submission/outline.json")
        write(run.path, data)
        with patch.object(agent, "render", side_effect=ValueError("Injected export failure")) as build:
            for i in range(3):
                if i:
                    slide = dict(data["slides"][0], title=f"בדיקת תיקון מספר {i}")
                    run.put([slide], reason="Injected change for retry test")
                run.check()
                self.assertEqual(run.build("outline.json", "deck.pptx")["status"], "failed")
            with self.assertRaisesRegex(ValueError, "No more builds"):
                run.build("outline.json", "deck.pptx")
            self.assertEqual(build.call_count, 3)
        self.assertEqual(run.finish()["status"], "failed")
        self.assertEqual(len(list(run.folder.glob("attempt-*/checks.json"))), 3)

    def test_chatopenai_transport_and_false_success(self):
        """Exercise the actual client serializer, not the external API."""
        run = self.new_run()
        requests = []

        def respond(request):
            req = json.loads(request.content)
            requests.append(req)
            msg = {"role": "assistant", "content": "Finished"}
            if len(requests) == 1:
                msg = {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "read_1", "type": "function", "function": {"name": "read_file",
                     "arguments": json.dumps({"file_path": SKILL})}}]}
            return httpx.Response(200, json={"id": "test", "object": "chat.completion",
                "created": 1, "model": "gpt-4.1", "choices": [{"index": 0, "message": msg,
                "finish_reason": "tool_calls" if len(requests) == 1 else "stop"}]})

        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            model = ChatOpenAI(model="gpt-4.1", api_key="offline-test", http_client=client, http_socket_options=(),
                               max_retries=0, base_url="https://example.invalid/v1")
            graph = agent.make_agent(model, run)
            graph.invoke({"messages": [{"role": "user", "content": agent.brief_prompt()}]},
                         {"recursion_limit": 12})
        self.assertTrue(run.skill_read)
        self.assertEqual({t["function"]["name"] for t in requests[0]["tools"]}, agent.ALLOWED)
        self.assertEqual(run.calls, 2)
        self.assertEqual(run.finish()["status"], "failed")


if __name__ == "__main__":
    unittest.main()
