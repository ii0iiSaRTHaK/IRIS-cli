"""Workspace-scoped tools exposed to the model."""
from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from pathlib import Path
from typing import Callable

MAX_FILE_BYTES = 200_000
MAX_OUTPUT_CHARS = 12_000
IGNORED_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".pytest_cache", ".iris", ".uv-cache", ".next", "dist", "build"}
DESTRUCTIVE_PATTERNS = (
    re.compile(r"(?:^|[;&|\s])rm(?:\.exe)?(?:\s|$)", re.I),
    re.compile(r"\b(remove-item|del|rmdir|rd)(?:\.exe)?\b", re.I),
    re.compile(r"\bgit\s+push\b", re.I),
    re.compile(r"\bpip(?:3)?\s+install\b", re.I),
    re.compile(r"\buv\s+pip\s+install\b", re.I),
    re.compile(r"\bformat(?:\.com)?\s+[a-z]:", re.I),
)


class ToolError(Exception):
    """An expected, safe-to-report tool failure."""


def workspace_path(root: Path, user_path: str) -> Path:
    """Resolve a path and reject traversal and symlinks escaping the workspace."""
    base = root.resolve()
    candidate = (base / user_path).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ToolError(f"Path escapes workspace: {user_path}") from exc
    return candidate


def list_files(root: Path, path: str = ".", pattern: str = "*") -> str:
    base = workspace_path(root, path)
    if not base.is_dir():
        raise ToolError(f"Not a directory: {path}")
    found: list[str] = []
    for current, dirs, files in os.walk(base, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not (Path(current) / d).is_symlink())
        for filename in sorted(files):
            full = Path(current) / filename
            relative = full.relative_to(root.resolve()).as_posix()
            if fnmatch.fnmatch(filename, pattern) or fnmatch.fnmatch(relative, pattern):
                found.append(relative)
                if len(found) >= 1000:
                    return "\n".join(found) + "\n… file list capped at 1000 entries"
    return "\n".join(found) if found else "No matching files."


def read_file(root: Path, path: str) -> str:
    target = workspace_path(root, path)
    if not target.is_file():
        raise ToolError(f"File not found: {path}")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ToolError(f"File exceeds {MAX_FILE_BYTES} byte read limit: {path}")
    try:
        return target.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ToolError(f"File is not UTF-8 text: {path}") from exc


def write_file(root: Path, path: str, content: str) -> str:
    target = workspace_path(root, path)
    if len(content.encode("utf-8")) > MAX_FILE_BYTES:
        raise ToolError(f"File exceeds {MAX_FILE_BYTES} byte write limit")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="")
    return f"Wrote {target.relative_to(root.resolve()).as_posix()} ({len(content)} characters)."


def replace_in_file(root: Path, path: str, find: str, replace: str, all: bool = False) -> str:
    if not find:
        raise ToolError("find must not be empty")
    target = workspace_path(root, path)
    if not target.is_file():
        raise ToolError(f"File not found: {path}")
    content = read_file(root, path)
    count = content.count(find)
    if count == 0:
        raise ToolError(f"Text to replace was not found in {path}")
    updated = content.replace(find, replace) if all else content.replace(find, replace, 1)
    target.write_text(updated, encoding="utf-8", newline="")
    return f"Replaced {min(count, count if all else 1)} occurrence(s) in {path}."


def search_in_files(root: Path, query: str, path: str = ".", pattern: str = "*") -> str:
    if not query:
        raise ToolError("query must not be empty")
    base = workspace_path(root, path)
    candidates = [base] if base.is_file() else (p for p in base.rglob("*") if p.is_file() and not any(part in IGNORED_DIRS for part in p.relative_to(root.resolve()).parts))
    lines: list[str] = []
    for file in candidates:
        if not fnmatch.fnmatch(file.name, pattern) or file.stat().st_size > MAX_FILE_BYTES:
            continue
        try:
            for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
                if query.casefold() in line.casefold():
                    lines.append(f"{file.relative_to(root.resolve()).as_posix()}:{number}: {line}")
                    if len(lines) >= 500:
                        return "\n".join(lines) + "\n… results capped at 500"
        except (UnicodeDecodeError, OSError):
            continue
    return "\n".join(lines) if lines else "No matches."


def is_destructive(command: str) -> bool:
    return any(pattern.search(command) for pattern in DESTRUCTIVE_PATTERNS)


def run_command(root: Path, command: str, timeout: int = 30, confirm: Callable[[str], bool] | None = None) -> str:
    if not command.strip():
        raise ToolError("command must not be empty")
    if is_destructive(command) and (confirm is None or not confirm(command)):
        return "Command cancelled: confirmation was not granted."
    try:
        result = subprocess.run(command, cwd=root, shell=True, capture_output=True, text=True,
                                timeout=max(1, min(timeout, 300)), errors="replace")
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes): stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes): stderr = stderr.decode(errors="replace")
        body = (stdout + ("\n" if stdout and stderr else "") + stderr)[:MAX_OUTPUT_CHARS]
        return f"Timed out after {timeout}s. Partial output:\n{body}"
    output = "\n".join(part for part in (result.stdout.rstrip(), result.stderr.rstrip()) if part)
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[:MAX_OUTPUT_CHARS] + "\n… output truncated"
    return f"Exit code: {result.returncode}\n{output or '(no output)'}"
