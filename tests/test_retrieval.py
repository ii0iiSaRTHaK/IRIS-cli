from pathlib import Path
from types import SimpleNamespace

from gagent.retrieval import index_stats, index_workspace, retrieve
from gagent import retrieval


REFERENCE_FILES = len(list((Path(retrieval.__file__).with_name("knowledge")).glob("*.md")))


class FakeEmbedModels:
    def __init__(self):
        self.calls = []

    def embed_content(self, *, model, contents, config):
        self.calls.append((model, list(contents), config.task_type))
        vectors = []
        for content in contents:
            lowered = content.lower()
            vectors.append(SimpleNamespace(values=[
                float("flask" in lowered),
                float("health" in lowered),
                float("react" in lowered),
                float("authentication" in lowered or "auth" in lowered),
                0.1,
            ]))
        return SimpleNamespace(embeddings=vectors)


def test_index_is_incremental_and_skips_secrets_and_generated_files(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("from flask import Flask\n# health route\n", encoding="utf-8")
    (tmp_path / ".env").write_text("GEMINI_API_KEY=not-for-index\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "package.py").write_text("generated", encoding="utf-8")
    client = SimpleNamespace(models=FakeEmbedModels())

    first = index_workspace(client, tmp_path)
    assert first["files"] == 1 + REFERENCE_FILES
    assert first["chunks"] == 1 + REFERENCE_FILES
    assert client.models.calls[0][0] == "gemini-embedding-001"
    assert client.models.calls[0][2] == "RETRIEVAL_DOCUMENT"

    second = index_workspace(client, tmp_path)
    assert second["updated"] == 0
    assert len(client.models.calls) == 1

    (tmp_path / "src" / "app.py").write_text("from flask import Flask\n# health route\n# auth\n", encoding="utf-8")
    changed = index_workspace(client, tmp_path)
    assert changed["updated"] == 1
    assert index_stats(tmp_path) == {"files": 1 + REFERENCE_FILES, "chunks": 1 + REFERENCE_FILES, "indexed": True}


def test_new_workspace_reports_not_indexed(tmp_path: Path):
    assert index_stats(tmp_path) == {"files": 0, "chunks": 0, "indexed": False}


def test_semantic_retrieval_returns_source_and_line_numbers(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("from flask import Flask\n\ndef health():\n    return {'status': 'ok'}\n", encoding="utf-8")
    (tmp_path / "src" / "ui.tsx").write_text("export function Button() { return null }\n", encoding="utf-8")
    client = SimpleNamespace(models=FakeEmbedModels())
    index_workspace(client, tmp_path)

    results = retrieve(client, tmp_path, "How is the Flask health endpoint implemented?")

    assert results
    assert results[0]["path"] == "src/app.py"
    assert results[0]["start_line"] == 1
    assert "def health" in results[0]["content"]
    assert client.models.calls[-1][2] == "CODE_RETRIEVAL_QUERY"


def test_removed_file_is_removed_from_index(tmp_path: Path):
    source = tmp_path / "guide.md"
    source.write_text("React health integration", encoding="utf-8")
    client = SimpleNamespace(models=FakeEmbedModels())
    index_workspace(client, tmp_path)
    source.unlink()

    stats = index_workspace(client, tmp_path)

    assert stats == {"files": REFERENCE_FILES, "chunks": REFERENCE_FILES, "updated": 0, "removed": 1}
