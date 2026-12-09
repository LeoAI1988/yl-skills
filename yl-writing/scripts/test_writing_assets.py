import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from writing_assets import WritingAssets


class SourceAccessTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        body = self.root / "source.md"
        body.write_text("# 正文\n\n允许阅读的原段\n\n未授权的说明\n", encoding="utf-8")
        private = self.root / "80_私人档案"
        private.mkdir()
        private_body = private / "entry.md"
        private_body.write_text("私人事实", encoding="utf-8")
        self.row = {"source_id": "sample", "title": "Sample", "path": str(body),
                    "kind": "source", "authorship": "user_owned", "index": True,
                    "allowed_spans": [[3, 3]], "review_status": "unreviewed"}
        external = {**self.row, "source_id": "third-party", "authorship": "third_party"}
        restricted = {**self.row, "source_id": "private", "path": str(private_body)}
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text(json.dumps({"sources": [self.row, external, restricted]}), encoding="utf-8")
        self.profile = self.root / "profile.json"
        self.profile.write_text(json.dumps({
            "core_root": str(Path(__file__).resolve().parents[2]),
            "knowledge_root": str(self.root),
            "retrieval": {"manifest": str(self.manifest), "index_dir": str(self.root / "index")},
        }), encoding="utf-8")
        self.service = WritingAssets(self.profile)

    def test_full_read_preserves_the_registered_span(self):
        result = self.service.read_asset("source:sample")
        self.assertEqual(result["text"], "允许阅读的原段")
        self.assertEqual(result["line_numbers"], [3])
        self.assertEqual(result["review_status"], "unreviewed")
        self.assertNotIn("未授权", result["text"])

    def test_external_private_and_arbitrary_paths_are_unavailable(self):
        for asset_id in ("source:third-party", "source:private", "../../source.md"):
            with self.subTest(asset_id=asset_id), self.assertRaises(ValueError):
                self.service.read_asset(asset_id)

    def test_revoked_source_is_rejected_during_an_existing_session(self):
        self.manifest.write_text(json.dumps({"sources": [{**self.row, "index": False}]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "registration changed"):
            self.service.read_asset("source:sample")

    def test_unknown_scope_is_reported_instead_of_silent_empty_result(self):
        with self.assertRaisesRegex(ValueError, "Unknown writing scope"):
            self.service.list_assets("typo")
        with self.assertRaisesRegex(ValueError, "Unknown writing scope"):
            self.service.search_assets("test", scope="typo")


class ScopeGrantTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)

        def fixture(relative, text):
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            return path

        core = root / "core"
        retrieval = Path("yl-knowledge-search/scripts/retrieval.py")
        (core / retrieval).parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).resolve().parents[2] / retrieval, core / retrieval)
        fixture("core/release.json", json.dumps({"skills": {"yl-example": {"subcategory": "writing"}}}))
        fixture("core/yl-example/SKILL.md", "needle workflow")
        body = fixture("source.md", "allowed text\nprivate annotation")
        row = {"source_id": "sample", "title": "Sample", "path": str(body), "kind": "source",
               "authorship": "user_owned", "index": True, "allowed_spans": [[1, 1]]}
        manifest = fixture("manifest.json", json.dumps({"sources": [
            row, {**row, "source_id": "third-party", "authorship": "third_party"}]}))
        roots = []
        for scope in ("sales", "skills"):
            path = fixture("references/" + scope + "/notes.md", "needle reference " + scope)
            roots.append({"path": str(path.parent), "scope": scope})
        fixture("04_表达资产/entry.md", "needle expression")
        fixture("05_知识原子/条目/entry.md", "needle atom")
        self.profile = fixture("profile.json", json.dumps({
            "core_root": str(core), "knowledge_root": str(root), "writing": {"reference_roots": roots},
            "retrieval": {"manifest": str(manifest), "index_dir": str(root / "index")}}))
        self.extra = {"id": "task:one", "title": "Task input", "scope": "sales",
                      "path": str(fixture("explicit.md", "needle explicit"))}
        self.service = WritingAssets(self.profile, [self.extra])
        self.service.retrieval.tokenizer = Mock(return_value=object())
        self.service.retrieval.tokens = Mock(side_effect=lambda query, tokenizer: query.split())
        self.service.retrieval.search = Mock(return_value={"results": []})

    def test_empty_grant_hides_private_scopes_ids_and_cached_passages(self):
        service = self.service
        service.search_assets("needle", "all_local", limit=12)
        permitted = {"task:one", "skill:yl-example/SKILL.md"}
        hidden = set(service._texts) - permitted
        self.assertEqual(len(hidden), 4)
        service.restrict_to_scopes(set())
        self.assertEqual(service._texts, {})
        scopes = {item["scope"]: item["count"] for item in service.list_scopes()["scopes"]}
        self.assertEqual(scopes, {"skills": 1, "sales": 1})
        for scope in scopes:
            rows = service.list_assets(scope)["items"]
            self.assertEqual(len(rows), 1)
            self.assertIn(rows[0]["id"], permitted)
        results = service.search_assets("needle", "all_local")["results"]
        self.assertEqual({r["id"] for r in results}, permitted)
        self.assertEqual(service.read_asset("task:one")["text"], "needle explicit")
        for asset_id in hidden | {"source:sample"}:
            with self.subTest(asset_id=asset_id), self.assertRaises(ValueError):
                service.read_asset(asset_id)
        for scope in ("knowledge", "atoms", "expressions"):
            with self.assertRaises(ValueError):
                service.search_assets("needle", scope)
            with self.assertRaises(ValueError):
                service.list_assets(scope)
        service.retrieval.search.assert_not_called()

    def test_granted_scopes_preserve_registered_knowledge_filter_and_line_spans(self):
        service = self.service
        service.restrict_to_scopes({"knowledge", "atoms"})
        self.assertEqual(service.list_assets("knowledge")["total"], 1)
        self.assertEqual(service.list_assets("atoms")["total"], 1)
        self.assertEqual(service.list_assets("sales")["total"], 1)
        self.assertEqual(len(service.search_assets("needle", "all_local")["results"]), 3)
        self.assertEqual(service.read_asset("source:sample")["text"], "allowed text")
        service.search_assets("needle", "knowledge", mode="semantic")
        self.assertEqual(service.retrieval.search.call_args.kwargs["source_ids"], {"sample"})
        service.restrict_to_scopes(set())
        for grant in ({"unknown"}, {"knowledge"}, {"all_local"}):
            with self.subTest(grant=grant), self.assertRaises(ValueError):
                service.restrict_to_scopes(grant)

    def test_explicit_knowledge_label_does_not_enable_the_registered_library(self):
        service = WritingAssets(self.profile, [{**self.extra, "scope": "knowledge"}])
        service.restrict_to_scopes(set())
        service.retrieval.tokenizer = Mock(return_value=object())
        service.retrieval.tokens = Mock(return_value=["needle"])
        service.retrieval.search = Mock()
        self.assertEqual([r["id"] for r in service.list_assets("knowledge")["items"]], ["task:one"])
        self.assertEqual([r["id"] for r in service.search_assets("needle")["results"]], ["task:one"])
        service.retrieval.search.assert_not_called()


if __name__ == "__main__":
    unittest.main()
