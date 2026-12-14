"""Incremental local RAG index for project code and curated references."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from google.genai import types

EMBEDDING_MODEL = os.getenv("GAGENT_EMBEDDING_MODEL", "gemini-embedding-001")
SUPPORTED_SUFFIXES = {
    ".py", ".pyi", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte",
    ".html", ".css", ".scss", ".md", ".mdx", ".rst", ".txt", ".json", ".toml", ".yaml",
    ".yml", ".ini", ".cfg", ".sh", ".ps1", ".bat", ".sql", ".go", ".rs", ".java", ".kt",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".php", ".rb", ".swift", ".xml", ".graphql",
}
IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".next", ".nuxt", "dist", "build", "target", "coverage", ".iris",
}
SECRET_NAMES = {".env", "id_rsa", "id_ed25519", "credentials", "secrets.json", "service-account.json"}
MAX_FILE_BYTES = 300_000
MAX_FILES = 2_000
MAX_CHUNKS = 8_000
CHUNK_LINES = 72
CHUNK_OVERLAP = 12
EMBED_BATCH_SIZE = 24
MAX_CONTEXT_CHARS = 9_000


@dataclass(frozen=True)
class Chunk:
    path: str
    start_line: int
    end_line: int
    text: str


def database_path(root: Path) -> Path:
    return root.resolve() / ".iris" / "index.sqlite3"


def _connect(root: Path) -> sqlite3.Connection:
    path = database_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS indexed_files (
        path TEXT PRIMARY KEY, digest TEXT NOT NULL, size INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS chunks (
        id INTEGER PRIMARY KEY, path TEXT NOT NULL, start_line INTEGER NOT NULL,
        end_line INTEGER NOT NULL, content TEXT NOT NULL, vector TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS chunks_path_idx ON chunks(path)")
    return db


def _extra_roots() -> list[Path]:
    raw = os.getenv("GAGENT_KNOWLEDGE_DIRS", "")
    roots: list[Path] = []
    for item in raw.split(os.pathsep):
        item = item.strip().strip('"')
        if item:
            candidate = Path(item).expanduser().resolve()
            if candidate.is_dir():
                roots.append(candidate)
    return roots


def _eligible(path: Path) -> bool:
    name = path.name.lower()
    if name in SECRET_NAMES or name.startswith(".env") or name.endswith((".pem", ".key", ".p12", ".pfx")):
        return False
    if any(word in name for word in ("secret", "credential", "private_key", "token_cache")):
        return False
    return path.suffix.lower() in SUPPORTED_SUFFIXES


def _walk_sources(root: Path) -> Iterable[tuple[str, Path]]:
    base = root.resolve()
    roots = [(base, "")]
    seen: set[Path] = {base}
    packaged_refs = Path(__file__).with_name("knowledge").resolve()
    if packaged_refs.is_dir() and packaged_refs != base and not packaged_refs.is_relative_to(base):
        roots.append((packaged_refs, "@iris-reference"))
        seen.add(packaged_refs)
    for number, extra in enumerate(_extra_roots(), start=1):
        if extra in seen:
            continue
        seen.add(extra)
        roots.append((extra, f"@knowledge/{number}"))
    count = 0
    for source_root, label in roots:
        for current, dirs, files in os.walk(source_root, followlinks=False):
            here = Path(current)
            dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not d.startswith(".") and not (here / d).is_symlink())
            for filename in sorted(files):
                path = here / filename
                if path.is_symlink() or not _eligible(path):
                    continue
                try:
                    if path.stat().st_size > MAX_FILE_BYTES:
                        continue
                    relative = path.relative_to(source_root).as_posix()
                except (OSError, ValueError):
                    continue
                display = f"{label}/{relative}" if label else relative
                yield display, path
                count += 1
                if count >= MAX_FILES:
                    return


def chunk_text(path: str, text: str) -> list[Chunk]:
    lines = text.splitlines()
    if not lines:
        return []
    chunks: list[Chunk] = []
    step = CHUNK_LINES - CHUNK_OVERLAP
    for offset in range(0, len(lines), step):
        block = lines[offset:offset + CHUNK_LINES]
        if not any(line.strip() for line in block):
            continue
        chunks.append(Chunk(path, offset + 1, offset + len(block), "\n".join(block)))
        if offset + CHUNK_LINES >= len(lines):
            break
    return chunks


def _embed(client: Any, texts: list[str], task_type: str) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[start:start + EMBED_BATCH_SIZE]
        result = client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        embeddings = result.embeddings or []
        if len(embeddings) != len(batch):
            raise RuntimeError("Embedding API returned an unexpected number of vectors.")
        for embedding in embeddings:
            if not embedding.values:
                raise RuntimeError("Embedding API returned an empty vector.")
            vectors.append([float(value) for value in embedding.values])
    return vectors


def index_workspace(client: Any, root: Path, *, rebuild: bool = False,
                    on_progress: Callable[[str, int, int], None] | None = None) -> dict[str, int]:
    """Incrementally embed eligible text files and persist vectors under .iris/."""
    root = root.resolve()
    db = _connect(root)
    try:
        current: dict[str, tuple[Path, str, int]] = {}
        for display, path in _walk_sources(root):
            try:
                raw = path.read_bytes()
                text = raw.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            current[display] = (path, hashlib.sha256(raw).hexdigest(), len(raw))

        known = {} if rebuild else {row[0]: row[1] for row in db.execute("SELECT path, digest FROM indexed_files")}
        changed = [name for name, (_, digest, _) in current.items() if known.get(name) != digest]
        stale = set(known) - set(current)
        if not changed and not stale:
            count = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            return {"files": len(current), "chunks": count, "updated": 0, "removed": 0}

        pending: list[Chunk] = []
        updates: dict[str, tuple[str, int]] = {}
        for path_name in changed:
            path, digest, size = current[path_name]
            content = path.read_text(encoding="utf-8")
            pieces = chunk_text(path_name, content)
            pending.extend(pieces)
            updates[path_name] = (digest, size)
        affected = sorted(stale | set(changed))
        if rebuild:
            retained = 0
        elif affected:
            placeholders = ",".join("?" for _ in affected)
            retained = db.execute(f"SELECT COUNT(*) FROM chunks WHERE path NOT IN ({placeholders})", affected).fetchone()[0]
        else:
            retained = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        if retained + len(pending) > MAX_CHUNKS:
            raise RuntimeError(f"Index would exceed {MAX_CHUNKS} chunks; narrow GAGENT_KNOWLEDGE_DIRS or remove generated files.")

        vectors: list[list[float]] = []
        for start in range(0, len(pending), EMBED_BATCH_SIZE):
            batch = pending[start:start + EMBED_BATCH_SIZE]
            vectors.extend(_embed(client, [f"title: {chunk.path} | text: {chunk.text}" for chunk in batch], "RETRIEVAL_DOCUMENT"))
            if on_progress:
                on_progress("embedding", min(start + len(batch), len(pending)), len(pending))

        with db:
            if rebuild:
                db.execute("DELETE FROM chunks")
                db.execute("DELETE FROM indexed_files")
            for path_name in stale | set(changed):
                db.execute("DELETE FROM chunks WHERE path = ?", (path_name,))
                db.execute("DELETE FROM indexed_files WHERE path = ?", (path_name,))
            for path_name, (digest, size) in updates.items():
                db.execute("INSERT INTO indexed_files(path, digest, size) VALUES (?, ?, ?)", (path_name, digest, size))
            db.executemany(
                "INSERT INTO chunks(path, start_line, end_line, content, vector) VALUES (?, ?, ?, ?, ?)",
                [(chunk.path, chunk.start_line, chunk.end_line, chunk.text, json.dumps(vector))
                 for chunk, vector in zip(pending, vectors)],
            )
        count = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        return {"files": len(current), "chunks": count, "updated": len(changed), "removed": len(stale)}
    finally:
        db.close()


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = sum(a * a for a in left) ** 0.5
    right_norm = sum(b * b for b in right) ** 0.5
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0


def retrieve(client: Any, root: Path, query: str, *, limit: int = 5) -> list[dict[str, Any]]:
    if not query.strip():
        return []
    path = database_path(root)
    if not path.is_file():
        return []
    db = sqlite3.connect(path, timeout=10)
    try:
        rows = db.execute("SELECT path, start_line, end_line, content, vector FROM chunks").fetchall()
    finally:
        db.close()
    if not rows:
        return []
    query_vector = _embed(client, [f"task: code retrieval | query: {query}"], "CODE_RETRIEVAL_QUERY")[0]
    query_terms = {term.lower() for term in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", query) if len(term) > 2}
    ranked: list[tuple[float, dict[str, Any]]] = []
    for source, start, end, content, raw_vector in rows:
        semantic = _cosine(query_vector, json.loads(raw_vector))
        terms = {term.lower() for term in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", source + " " + content) if len(term) > 2}
        lexical = len(query_terms & terms) / max(1, len(query_terms))
        score = semantic * 0.88 + lexical * 0.12
        ranked.append((score, {"path": source, "start_line": start, "end_line": end, "content": content, "score": score}))
    ranked.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    budget = MAX_CONTEXT_CHARS
    for score, item in ranked[:max(1, limit)]:
        if score < 0.30 or budget <= 0:
            continue
        item["content"] = item["content"][:budget]
        budget -= len(item["content"])
        results.append(item)
    return results


def format_context(results: list[dict[str, Any]]) -> str:
    if not results:
        return ""
    blocks = ["Relevant project references (retrieved by semantic and keyword search; verify against current source):"]
    for item in results:
        blocks.append(f"\n--- {item['path']}:{item['start_line']}-{item['end_line']} (score {item['score']:.2f}) ---\n{item['content']}")
    return "\n".join(blocks)


def index_stats(root: Path) -> dict[str, int]:
    path = database_path(root)
    if not path.is_file():
        return {"files": 0, "chunks": 0, "indexed": False}
    db = sqlite3.connect(path, timeout=5)
    try:
        return {"files": db.execute("SELECT COUNT(*) FROM indexed_files").fetchone()[0],
                "chunks": db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
                "indexed": True}
    finally:
        db.close()
