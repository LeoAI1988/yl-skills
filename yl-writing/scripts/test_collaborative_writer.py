"""Regression checks for paid-call state, advisory review and unmodified writer output."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import collaborative_writer as writer


class FakeAssets:
    def __init__(self, *args):
        self.scopes = ["input", "skills", "knowledge", "expressions"]

    def restrict_to_scopes(self, scopes):
        self.scopes = sorted({"input", "skills", *scopes})

    def list_scopes(self):
        return {"scopes": [{"scope": name, "count": 1} for name in self.scopes]}

    def read_asset(self, asset_id):
        return {"id": asset_id, "text": "Actual source", "source_sha256": "fixture"}


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = {"model": "fixture/model", "url": "https://example.invalid/chat",
                       "response_provider": "fixture", "max_tokens": 12000}
        writer.atomic_json(self.root / "config.json", self.config)
        writer.atomic_json(self.root / "profile.json", {
            "core_root": str(self.root / "core"),
            "writing": {"collaboration": {"config_file": str(self.root / "config.json")}},
        })
        self.request = self.root / "request.txt"
        self.request.write_text("作者完整原话，保留这个说法。", encoding="utf-8")
        self.run = self.root / "run"

    def invoke(self, stage, live=False, extra=(), stdout=None):
        args = ["writer", "--profile", str(self.root / "profile.json"),
                "--run", str(self.run), "--stage", stage,
                "--request-file", str(self.request), *extra]
        if live:
            args.append("--live")
        with patch("sys.argv", args), patch.object(writer, "WritingAssets", FakeAssets), contextlib.redirect_stdout(stdout or io.StringIO()):
            return writer.main()

    def fake_execute(self, config, messages, assets, receipt_path, maximum):
        text = "# 原标题\n\n原文里有长句。\n下一段不磨平。\n"
        messages.append({"role": "assistant", "content": text})
        receipt = {"status": "complete", "content": text, "requests": [], "tools": []}
        writer.atomic_json(receipt_path, receipt)
        return text, receipt

    def preflight(self):
        stdout = io.StringIO()
        with contextlib.ExitStack() as stack:
            for obj, name in [(writer, "execute"), (writer, "atomic_json"), (writer.os, "open"),
                              (Path, "write_bytes"), (Path, "mkdir")]:
                stack.enter_context(patch.object(obj, name, side_effect=AssertionError(name + " during preflight")))
            self.assertEqual(self.invoke("draft", stdout=stdout), 0)
        return json.loads(stdout.getvalue())

    def test_dry_run_makes_no_session(self):
        self.assertTrue(self.preflight()["dry_run"])
        self.assertFalse(self.run.exists())

    def test_raw_output_identical_and_duplicate_does_not_pay(self):
        with patch.object(writer, "execute", side_effect=self.fake_execute) as execute:
            self.assertEqual(self.invoke("draft", live=True), 0)
            self.assertEqual(self.preflight()["status"], "already_complete")
            self.assertEqual(self.invoke("draft", live=True), 0)
            self.assertEqual(execute.call_count, 1)
        session = writer.read_json(self.run / "session.json")
        turn = session["turns"][0]
        receipt = writer.read_json(turn["receipt"])
        self.assertEqual(Path(turn["output"]).read_bytes(), receipt["content"].encode("utf-8"))
        self.assertFalse((self.run / ".writer.lock").exists())

    def test_feedback_exact_review_advisory_and_body_untouched(self):
        with patch.object(writer, "execute", side_effect=self.fake_execute):
            self.invoke("draft", live=True)
        body = next(self.run.glob("*_draft.md"))
        original = body.read_bytes()
        with patch.object(writer, "execute") as execute:
            self.invoke("feedback")
            self.invoke("review")
            self.invoke("review")
            execute.assert_not_called()
        session = writer.read_json(self.run / "session.json")
        self.assertEqual(session["messages"][-2]["content"], self.request.read_text(encoding="utf-8"))
        self.assertTrue(session["messages"][-1]["content"].startswith("【正文外的审校建议"))
        self.assertEqual(body.read_bytes(), original)

    def test_failure_requires_explicit_resume_and_no_duplicate_prompt(self):
        with patch.object(writer, "execute", return_value=(None, {"status": "failed", "error": "fixture"})):
            self.assertEqual(self.invoke("draft", live=True), 1)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.invoke("draft", live=True)
        with patch.object(writer, "execute", side_effect=self.fake_execute):
            self.assertEqual(self.invoke("draft", live=True, extra=["--resume"]), 0)
        session = writer.read_json(self.run / "session.json")
        self.assertEqual(len([row for row in session["messages"] if row["role"] == "user"]), 1)

    def test_pending_request_does_not_pay_twice(self):
        self.run.mkdir()
        (self.run / ".writer.lock").write_text("fixture", encoding="utf-8")
        with patch.object(writer, "execute") as execute, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.invoke("draft", live=True)
        execute.assert_not_called()

    def test_extra_assets_survive_followup_without_repeating_argument(self):
        source = self.root / "source.md"
        source.write_text("本次完整素材", encoding="utf-8")
        extra = self.root / "extra.json"
        writer.atomic_json(extra, [{"id": "input:one", "title": "Source", "scope": "input", "path": str(source)}])
        self.invoke("feedback", extra=["--extra-assets", str(extra)])
        self.invoke("review")
        session = writer.read_json(self.run / "session.json")
        self.assertEqual(session["materials"][0]["id"], "input:one")
        self.invoke("review", extra=["--extra-assets", str(extra)])
        self.assertEqual(len(writer.read_json(self.run / "session.json")["materials"]), 1)

    def test_saved_complete_receipt_recovers_without_paid_call(self):
        def interrupted_after_receipt(*args):
            self.fake_execute(*args)
            raise KeyboardInterrupt

        with patch.object(writer, "execute", side_effect=interrupted_after_receipt), self.assertRaises(KeyboardInterrupt):
            self.invoke("draft", live=True)
        session_path = self.run / "session.json"
        original_session = session_path.read_bytes()
        self.assertEqual(self.preflight()["status"], "recovery_available")
        self.assertEqual(session_path.read_bytes(), original_session)
        self.assertFalse(list(self.run.glob("*.md")))
        with patch.object(writer, "execute") as execute:
            self.assertEqual(self.invoke("draft", live=True), 0)
            self.assertEqual(self.invoke("draft", live=True), 0)
            execute.assert_not_called()
        recovered = writer.read_json(session_path)
        self.assertEqual(recovered["phase"], "draft_complete")
        self.assertEqual(len(recovered["turns"]), 1)
        turn = recovered["turns"][0]
        self.assertEqual(Path(turn["output"]).read_bytes(), writer.read_json(turn["receipt"])["content"].encode("utf-8"))

    def test_partial_reply_and_usage_are_preserved(self):
        data = {"id": "fixture", "model": self.config["model"], "provider": "fixture",
                "choices": [{"finish_reason": "length", "message": {"role": "assistant", "content": "未完的原稿"}}],
                "usage": {"cost": 0.01, "completion_tokens": 3}}
        response = io.StringIO(json.dumps(data))
        with patch.object(writer, "key_from", return_value="fixture"), patch.object(writer.urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = response
            text, receipt = writer.execute(self.config, [], FakeAssets(), self.root / "receipt.json", 12000)
        self.assertEqual(receipt["status"], "partial")
        self.assertEqual(text, "未完的原稿")
        self.assertEqual(receipt["requests"][0]["usage"]["cost"], 0.01)

    def test_tool_round_then_complete_reply(self):
        common = {"model": self.config["model"], "provider": "fixture", "usage": {"cost": 0.01}}
        responses = [
            {**common, "choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": None, "tool_calls": [{"id": "call1", "type": "function",
                    "function": {"name": "read_asset", "arguments": '{"asset_id":"input:fixture"}'}}]}}]},
            {**common, "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "最终原稿\n"}}]},
        ]
        messages = []
        with patch.object(writer, "key_from", return_value="fixture"), patch.object(writer.urllib.request, "build_opener") as opener:
            opener.return_value.open.side_effect = [io.StringIO(json.dumps(item)) for item in responses]
            text, receipt = writer.execute(self.config, messages, FakeAssets(), self.root / "tools.json", 12000)
        self.assertEqual(text, "最终原稿\n")
        self.assertEqual(receipt["tools"][0]["source_sha256"], "fixture")
        self.assertEqual(len(receipt["requests"]), 2)
        self.assertIn("Actual source", messages[1]["content"])

    def test_http_payload_omits_local_tool_locators_from_old_and_new_turns(self):
        locator = str(self.root / "internal-locator-only.md")
        body = "Author supplied /example/article.md verbatim."
        source = {"id": "input:one", "source_path": locator, "source_sha256": "fixture",
                  "line_numbers": [3], "text": body}
        search = {"results": [{"id": "source:one", "path": locator, "raw_source": locator,
                               "source_sha256": "fixture", "lines": [3, 3], "preview": body}],
                  "warnings": ["semantic_unavailable: OSError: " + locator]}
        calls = [{"id": name, "type": "function", "function": {"name": name, "arguments": "{}"}}
                 for name in ["read_asset", "search_assets", "list_assets"]]
        messages = [{"role": "user", "content": body},
                    {"role": "assistant", "tool_calls": calls},
                    {"role": "tool", "tool_call_id": "read_asset", "content": json.dumps(source)},
                    {"role": "tool", "tool_call_id": "search_assets", "content": json.dumps(search)},
                    {"role": "tool", "tool_call_id": "list_assets", "content": json.dumps({"error": locator})}]
        common = {"model": self.config["model"], "provider": "fixture"}
        responses = [
            {**common, "choices": [{"finish_reason": "tool_calls", "message": {"role": "assistant", "tool_calls": calls}}]},
            {**common, "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "done"}}]},
        ]
        assets = Mock()
        assets.read_asset.return_value = source
        assets.search_assets.return_value = search
        assets.list_assets.side_effect = OSError(locator)
        with patch.object(writer, "key_from", return_value="fixture"), patch.object(writer.urllib.request, "build_opener") as opener:
            opener.return_value.open.side_effect = [io.StringIO(json.dumps(item)) for item in responses]
            _, receipt = writer.execute(self.config, messages, assets, self.root / "boundary.json", 12000)
        self.assertEqual(receipt["status"], "complete")
        for expected_count, call in zip([3, 6], opener.return_value.open.call_args_list, strict=True):
            data = call.args[0].data
            self.assertNotIn(b"internal-locator-only.md", data)
            sent = json.loads(data)["messages"]
            self.assertEqual(sent[0]["content"], body)
            tools = [json.loads(row["content"]) for row in sent if row["role"] == "tool"]
            self.assertEqual(len(tools), expected_count)
            for offset in range(0, expected_count, 3):
                self.assertEqual(tools[offset], {key: value for key, value in source.items() if key != "source_path"})
                self.assertEqual(tools[offset + 1]["results"][0],
                                 {key: value for key, value in search["results"][0].items() if key not in {"path", "raw_source"}})
                self.assertEqual(tools[offset + 1]["warnings"], ["semantic_unavailable"])
                self.assertIn("error", tools[offset + 2])
        self.assertEqual(json.loads(messages[2]["content"]), source)
        self.assertEqual(receipt["tools"][-1]["error"], locator)

    def assert_blocked(self, stage, extra=()):
        session_path = self.run / "session.json"
        previous = session_path.read_bytes()
        with patch.object(writer, "execute") as execute, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.invoke(stage, live=True, extra=extra)
        execute.assert_not_called()
        self.assertEqual(session_path.read_bytes(), previous)

    def test_configured_library_default_and_explicit_scope_selection(self):
        with patch.object(writer, "execute", side_effect=self.fake_execute) as execute:
            self.assertEqual(self.invoke("draft", live=True), 0)
            self.assertEqual(set(execute.call_args.args[2].scopes),
                             {"input", "skills", "knowledge", "expressions"})
        self.run = self.root / "selected"
        with patch.object(writer, "execute", side_effect=self.fake_execute) as execute:
            self.assertEqual(self.invoke("draft", live=True, extra=["--allow-scope", "knowledge"]), 0)
            self.assertEqual(set(execute.call_args.args[2].scopes), {"input", "skills", "knowledge"})

    def test_legacy_completed_request_is_reused(self):
        with patch.object(writer, "execute", side_effect=self.fake_execute):
            self.assertEqual(self.invoke("draft", live=True), 0)
        session_path = self.run / "session.json"
        old = writer.read_json(session_path)
        identity = {"stage": "draft", "request": self.request.read_text(encoding="utf-8"),
                    "model": self.config["model"], "materials": []}
        old["last_request"] = writer.fingerprint(identity)
        for key in ("source_access", "model_destination", "request_options"):
            old.pop(key, None)
        writer.atomic_json(session_path, old)
        with patch.object(writer, "execute") as execute:
            self.assertEqual(self.invoke("draft", live=True), 0)
            execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
