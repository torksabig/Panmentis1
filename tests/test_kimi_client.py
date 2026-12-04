import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from company_brain.kimi_client import reason_about_action


class KimiClientTests(unittest.TestCase):
    def test_reasoning_uses_controlled_automation_route(self):
        captured = {}

        def fake_call(name, arguments, timeout=900):
            captured.update({"name": name, "arguments": arguments, "timeout": timeout})
            return "draft"

        with patch("company_brain.kimi_client.call_tool", side_effect=fake_call):
            self.assertEqual(reason_about_action("prepare follow-up", "Vincent", "2026-12-04", "https://slack", "C1"), "draft")
        self.assertEqual(captured["name"], "model_chat")
        self.assertEqual(captured["arguments"]["model"], "auto")
        self.assertEqual(captured["arguments"]["task_type"], "lightweight_automation")
        self.assertIn("Never invent", captured["arguments"]["system_prompt"])
        self.assertEqual(json.loads(captured["arguments"]["prompt"])["owner"], "Vincent")

