import unittest, json, subprocess, sys, tempfile, os
from pathlib import Path

SID = "01900000-0000-7000-8000-000000000001"


class Plans(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "plans" / (SID + ".json")

    def runhook(self, tool="", args=None, **kw):
        event = dict(session_id=SID, tool_name=tool, tool_input=args, **kw)
        r = subprocess.run(
            [sys.executable, "notes/hooks/plan.py"],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            env=dict(os.environ, NOTES_ROOT=str(self.root)),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "")

    def items(self):
        return json.loads(self.path.read_text("utf8"))["tabs"][0]["items"]

    def test_plan(self):
        self.runhook(
            "update_plan", {"plan": [{"step": "검토", "status": "in_progress"}]}
        )
        self.assertFalse(self.items()[0]["isDone"])
        self.runhook("update_plan", {"plan": [{"step": "검토", "status": "completed"}]})
        self.assertTrue(self.items()[0]["isDone"])

    def test_tasks(self):
        self.runhook(
            "TaskCreate", {"subject": "test"}, tool_response={"task": {"id": "2"}}
        )
        self.runhook("TaskUpdate", {"taskId": "2", "status": "completed"})
        self.assertTrue(self.items()[0]["isDone"])

    def test_no_guess(self):
        self.runhook("Bash", {"command": "secret"})
        self.assertFalse(self.path.exists())

    def test_todo(self):
        self.runhook("TodoWrite", {"todos": [{"content": "x", "status": "pending"}]})
        self.assertEqual(self.items()[0]["text"], "x")

    def test_rollout(self):
        log = self.root / ("rollout-" + SID + ".jsonl")
        log.write_text(
            json.dumps(
                {
                    "type": "response_item",
                    "payload": {
                        "type": "function_call",
                        "name": "update_plan",
                        "arguments": json.dumps(
                            {"plan": [{"step": "abc", "status": "pending"}]}
                        ),
                    },
                }
            ),
            "utf8",
        )
        self.runhook(transcript_path=str(log), hook_event_name="Stop")
        self.assertEqual(self.items()[0]["text"], "abc")

    def test_no_activity(self):
        log = self.root / ("rollout-" + SID + ".jsonl")
        log.write_text(
            json.dumps(
                {
                    "type": "response_item",
                    "payload": {"type": "custom_tool_call", "name": "exec"},
                }
            ),
            "utf8",
        )
        self.runhook(transcript_path=str(log), hook_event_name="Stop")
        self.assertFalse(self.path.exists())

    def test_delete(self):
        self.runhook(
            "TaskCreate", {"subject": "test"}, tool_response={"task": {"id": "2"}}
        )
        self.runhook("TaskUpdate", {"taskId": "2", "status": "deleted"})
        self.assertEqual(json.loads(self.path.read_text("utf8"))["tabs"], [])

    def test_parallel(self):
        from concurrent.futures import ThreadPoolExecutor

        def create(i):
            self.runhook(
                "TaskCreate",
                {"subject": str(i)},
                tool_response={"task": {"id": str(i)}},
            )

        with ThreadPoolExecutor(6) as pool:
            list(pool.map(create, range(6)))
        self.assertEqual(len(self.items()), 6)

    def test_mismatch(self):
        self.runhook(
            transcript_path=str(self.root / "other.jsonl"), hook_event_name="Stop"
        )
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
