from __future__ import annotations

from pathlib import Path
import hashlib
import os


class SecurityError(RuntimeError):
    """Raised when a tool request crosses the repository security boundary."""


class SafeWorkspace:
    IGNORED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}

    def __init__(self, root: str | Path, max_file_bytes: int = 200_000):
        self.root = Path(root).resolve()
        self.max_file_bytes = max_file_bytes
        if not self.root.is_dir():
            raise ValueError(f"Repository does not exist: {self.root}")
        self._initial_hashes = self.snapshot_hashes()

    def resolve(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise SecurityError(f"Path escapes repository: {relative_path}") from exc
        if any(part in self.IGNORED_DIRS for part in candidate.relative_to(self.root).parts):
            raise SecurityError(f"Path is inside an ignored directory: {relative_path}")
        return candidate

    def list_files(self, pattern: str = "*.py", limit: int = 200) -> list[str]:
        results: list[str] = []
        for path in self.root.rglob(pattern):
            relative = path.relative_to(self.root)
            if path.is_file() and not any(part in self.IGNORED_DIRS for part in relative.parts):
                results.append(relative.as_posix())
                if len(results) >= limit:
                    break
        return sorted(results)

    def read_text(self, relative_path: str, start_line: int = 1, end_line: int | None = None) -> str:
        path = self.resolve(relative_path)
        if not path.is_file():
            raise FileNotFoundError(relative_path)
        if path.stat().st_size > self.max_file_bytes:
            raise SecurityError(f"File exceeds {self.max_file_bytes} bytes: {relative_path}")
        lines = path.read_text(encoding="utf-8").splitlines()
        start = max(start_line - 1, 0)
        selected = lines[start:end_line]
        return "\n".join(f"{index + start + 1:4}: {line}" for index, line in enumerate(selected))

    def search(self, query: str, pattern: str = "*.py", limit: int = 50) -> list[str]:
        if not query:
            return []
        matches: list[str] = []
        for relative in self.list_files(pattern=pattern, limit=500):
            path = self.resolve(relative)
            for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if query.lower() in line.lower():
                    matches.append(f"{relative}:{line_number}:{line.strip()}")
                    if len(matches) >= limit:
                        return matches
        return matches

    def replace_text(self, relative_path: str, old_text: str, new_text: str) -> str:
        path = self.resolve(relative_path)
        if not path.is_file():
            raise FileNotFoundError(relative_path)
        content = path.read_text(encoding="utf-8")
        occurrences = content.count(old_text)
        if occurrences != 1:
            raise ValueError(f"old_text must match exactly once; found {occurrences}")
        path.write_text(content.replace(old_text, new_text, 1), encoding="utf-8")
        return relative_path

    def snapshot_hashes(self) -> dict[str, str]:
        hashes: dict[str, str] = {}
        for path in self.root.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(self.root)
            if any(part in self.IGNORED_DIRS for part in relative.parts):
                continue
            try:
                hashes[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                continue
        return hashes

    def changed_files(self) -> list[str]:
        current = self.snapshot_hashes()
        return sorted(
            path for path in set(self._initial_hashes) | set(current)
            if self._initial_hashes.get(path) != current.get(path)
        )

    def safe_environment(self) -> dict[str, str]:
        allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PYTHONPATH", "VIRTUAL_ENV"}
        environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        environment["PYTHONUTF8"] = "1"
        return environment

