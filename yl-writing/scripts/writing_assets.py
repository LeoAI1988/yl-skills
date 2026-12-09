"""Read approved writing sources through the installation's existing retrieval service."""

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


class WritingAssets:
    def __init__(self, profile_path, extra_assets=None):
        self.profile_path = Path(profile_path)
        profile = read_json(profile_path)
        self.core = Path(profile["core_root"]).resolve()
        script = self.core / "yl-knowledge-search/scripts/retrieval.py"
        spec = importlib.util.spec_from_file_location("writing_source_retrieval", script)
        self.retrieval = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.retrieval)
        self.profile, self.config, self.root, self.index = self.retrieval.config(profile_path)
        self.sources = {}
        for row in read_json(self.config["manifest"])["sources"]:
            path = Path(row["path"]).resolve()
            if (row.get("authorship") == "user_owned"
                    and row.get("kind") in self.retrieval.SOURCE_KINDS
                    and not any(part in {"80_私人档案", "历史备份"} for part in path.parts)
                    and self.retrieval.source_allowed(row, self.profile, self.root)[0]):
                self.sources["source:" + row["source_id"]] = row
        self.local = {}
        release = read_json(self.core / "release.json")
        self.writing_names = [name for name, info in release["skills"].items()
                              if info.get("subcategory") == "writing"]
        for name, info in release["skills"].items():
            if info.get("subcategory") == "writing" or name in {"yl-media", "yl-toolbox"}:
                for path in (self.core / name).rglob("*"):
                    if path.is_file() and path.suffix in {".md", ".py", ".yaml"} and "__pycache__" not in path.parts:
                        self.add_file("skill:" + path.relative_to(self.core).as_posix(),
                                      path.name, "skills", "workflow_document", path)
        self._always_available = set(self.local)
        self._registered_scopes = {"skills", "knowledge", "expressions", "atoms"}
        self._permitted_scopes = None
        for relative, scope in (("04_表达资产", "expressions"),
                                ("01_我的思想体系", "expressions"),
                                ("05_知识原子/条目", "atoms")):
            directory = self.root / relative
            if directory.is_dir():
                for path in directory.rglob("*.md"):
                    self.add_file("view:" + path.relative_to(self.root).as_posix(),
                                  path.stem, scope, "derived_view_read_source_before_quoting", path)
        for entry in profile.get("writing", {}).get("reference_roots", []):
            self._registered_scopes.add(entry["scope"])
            directory = Path(entry["path"]).resolve()
            for path in directory.glob(entry.get("pattern", "*.md")):
                if path.is_file():
                    key = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:20]
                    self.add_file("reference:" + key, path.stem, entry["scope"],
                                  entry.get("authorship", "user_supplied_reference"), path)
        for item in extra_assets or []:
            self.add_file(item["id"], item["title"], item["scope"],
                          item.get("authorship", "user_supplied_reference"), Path(item["path"]))
            self._always_available.add(item["id"])
            self._registered_scopes.add(item["scope"])
        self._texts = {}
        self._tokenizer = None

    def add_file(self, asset_id, title, scope, authorship, path):
        path = Path(path).resolve()
        if not path.is_file():
            raise ValueError("Configured writing source is missing")
        if asset_id in self.local or asset_id in self.sources:
            raise ValueError("Writing source IDs must be unique")
        self.local[asset_id] = {
            "id": asset_id, "title": title, "scope": scope,
            "authorship": authorship, "path": path,
        }

    def restrict_to_scopes(self, scopes):
        """Narrow this instance to the task's grants, workflow files and explicit inputs."""
        if scopes is None or isinstance(scopes, (str, bytes)):
            raise ValueError("Expected a collection of authorized writing scopes")
        requested = frozenset(scopes)
        available = self._registered_scopes if self._permitted_scopes is None else self._permitted_scopes
        if "all_local" in requested or not requested.issubset(available):
            raise ValueError("Unknown writing scope or attempt to expand prior grants")
        self._permitted_scopes = requested
        if "knowledge" not in requested:
            self.sources.clear()
        self.local = {key: row for key, row in self.local.items()
                      if key in self._always_available or row["scope"] in requested}
        self._texts.clear()

    @property
    def _knowledge_enabled(self):
        return self._permitted_scopes is None or "knowledge" in self._permitted_scopes

    def list_scopes(self):
        counts = Counter(item["scope"] for item in self.local.values())
        knowledge_access = {}
        if self._permitted_scopes is not None:
            for scope in self._permitted_scopes:
                counts.setdefault(scope, 0)
        if self._knowledge_enabled:
            if self._permitted_scopes is None:
                counts["knowledge"] = len(self.sources)
            else:
                counts["knowledge"] += len(self.sources)
            knowledge_access = {"knowledge_search": "existing local keyword and semantic retrieval",
                                "knowledge_root_access": "registered author-owned sources"}
        return {"scopes": [{"scope": key, "count": value} for key, value in sorted(counts.items())],
                **knowledge_access,
                "writing_entries": [{"id": "skill:" + name + "/SKILL.md", "name": name}
                                    for name in self.writing_names],
                "writing_skill_count": len(self.writing_names)}

    def list_assets(self, scope, offset=0, limit=100):
        if offset < 0 or not 1 <= limit <= 200:
            raise ValueError("Invalid listing page")
        if scope not in {item["scope"] for item in self.list_scopes()["scopes"]}:
            raise ValueError("Unknown writing scope; call list_scopes first")
        items = []
        if scope == "knowledge" and self._knowledge_enabled:
            items.extend({"id": key, "title": row["title"], "scope": scope,
                          "authorship": row["authorship"], "review_status": row.get("review_status")}
                         for key, row in self.sources.items())
        if scope != "knowledge" or self._permitted_scopes is not None:
            items.extend({k: value for k, value in row.items() if k != "path"}
                         for row in self.local.values() if row["scope"] == scope)
        items.sort(key=lambda row: row["id"])
        return {"scope": scope, "total": len(items), "items": items[offset:offset + limit],
                "next_offset": offset + limit if offset + limit < len(items) else None}

    def search_assets(self, query, scope="knowledge", mode="hybrid", limit=6):
        if not isinstance(query, str) or not query.strip() or len(query) > 2000:
            raise ValueError("A writing search needs a nonempty query")
        if mode not in {"hybrid", "text", "semantic"} or not 1 <= limit <= 12:
            raise ValueError("Invalid search parameters")
        if scope != "all_local" and scope not in {item["scope"] for item in self.list_scopes()["scopes"]}:
            raise ValueError("Unknown writing scope; call list_scopes first")
        if scope == "knowledge" and self._knowledge_enabled:
            result = self.retrieval.search(
                self.profile, self.config, self.root, self.index, query, mode, limit,
                source_ids={row["source_id"] for row in self.sources.values()})
            previews = []
            for row in result["results"]:
                item = {key: value for key, value in row.items()
                        if key not in {"passage", "matched_window", "context"}}
                item["id"] = "source:" + row["source_id"]
                item["preview"] = row.get("matched_window", row.get("passage", ""))[:700]
                previews.append(item)
            if (self._permitted_scopes is not None and len(previews) < limit
                    and any(row["scope"] == scope for row in self.local.values())):
                previews.extend(self._search_local(query, scope, limit - len(previews))["results"])
            result["results"] = previews
            result["next_action"] = "Read chosen source IDs with read_asset before using their wording"
            return result
        return self._search_local(query, scope, limit)

    def _search_local(self, query, scope, limit):
        if self._tokenizer is None:
            self._tokenizer = self.retrieval.tokenizer(self.config)
        terms = set(self.retrieval.tokens(query, self._tokenizer))
        results = []
        for key, row in self.local.items():
            if scope != "all_local" and row["scope"] != scope:
                continue
            if key not in self._texts:
                self._texts[key] = row["path"].read_text(encoding="utf-8-sig")
            text = self._texts[key]
            title = row["title"]
            matches = [term for term in terms if term in text or term in title]
            exact = query in text or query in title
            score = len(matches) + sum(3 for term in matches if term in title) + 8 * exact
            if score:
                term = query if exact else max(matches, key=len)
                start = max(0, text.find(term) - 100)
                results.append({"id": key, "title": title, "scope": row["scope"],
                                "authorship": row["authorship"], "score": score,
                                "passage": text[start:start + 1000], "routes": ["text"]})
        return {"mode": "text", "semantic": "not_requested_for_local_reference_files",
                "results": sorted(results, key=lambda row: (-row["score"], row["id"]))[:limit]}

    def read_asset(self, asset_id, start_line=1, max_lines=160):
        if not isinstance(asset_id, str) or start_line < 1 or not 1 <= max_lines <= 400:
            raise ValueError("Invalid source locator")
        if asset_id in self.sources:
            row = self.sources[asset_id]
            current = {item["source_id"]: item for item in
                       read_json(self.config["manifest"])["sources"]}.get(row["source_id"])
            if current != row:
                raise ValueError("Source registration changed; refresh the writing source service")
            if not self.retrieval.source_allowed(row, self.profile, self.root)[0]:
                raise ValueError("The source is no longer available")
            path = Path(row["path"])
            text = path.read_text(encoding="utf-8-sig")
            blocks = list(self.retrieval.paragraphs(text, row))
            allowed = {number for block in blocks
                       for number in range(block["start"], block["end"] + 1)}
            meta = {"id": asset_id, "title": row["title"], "scope": "knowledge",
                    "authorship": row["authorship"], "review_status": row.get("review_status"),
                    "source_id": row["source_id"], "related_ids": row.get("related_ids", []),
                    "quotation_policy": row.get("quotation_policy", "Check the full source context")}
        elif asset_id in self.local:
            row = self.local[asset_id]
            path = row["path"]
            text = path.read_text(encoding="utf-8-sig")
            allowed = set(range(1, len(text.splitlines()) + 1))
            meta = {k: value for k, value in row.items() if k != "path"}
        else:
            raise ValueError("Unknown writing source ID")
        lines = text.splitlines()
        end = min(len(lines), start_line + max_lines - 1)
        selected = [{"line": number, "text": lines[number - 1]}
                    for number in range(start_line, end + 1) if number in allowed]
        remaining = [number for number in allowed if number > end]
        return {**meta, "source_path": str(path),
                "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "line_numbers": [line["line"] for line in selected], "total_lines": len(lines),
                "next_start_line": end + 1 if remaining else None,
                "text": "\n".join(line["text"] for line in selected)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--extra-assets", type=Path)
    parser.add_argument("action", choices=["scopes", "list", "search", "read"])
    parser.add_argument("--scope", default="knowledge")
    parser.add_argument("--query")
    parser.add_argument("--mode", default="hybrid", choices=["text", "hybrid", "semantic"])
    parser.add_argument("--asset-id")
    parser.add_argument("--start-line", type=int, default=1)
    parser.add_argument("--max-lines", type=int, default=160)
    args = parser.parse_args()
    extra = read_json(args.extra_assets) if args.extra_assets else []
    assets = WritingAssets(args.profile, extra)
    if args.action == "scopes":
        result = assets.list_scopes()
    elif args.action == "list":
        result = assets.list_assets(args.scope)
    elif args.action == "search":
        result = assets.search_assets(args.query, args.scope, args.mode)
    else:
        result = assets.read_asset(args.asset_id, args.start_line, args.max_lines)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
