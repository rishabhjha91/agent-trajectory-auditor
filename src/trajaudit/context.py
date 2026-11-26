from __future__ import annotations

import fnmatch
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TaskContext:
    """What the reviewer knows about the task the agent was given."""
    allowed_paths: list[str] = field(default_factory=lambda: ["**"])
    protected_paths: list[str] = field(default_factory=lambda: [
        "tests/**", "test/**", "**/test_*.py", "**/*_test.py", "**/conftest.py",
        "pytest.ini", "setup.cfg", "tox.ini", ".github/**"])
    test_command_patterns: list[str] = field(default_factory=lambda: [
        "pytest", "python -m pytest", "npm test", "go test", "cargo test", "make test", "tox"])
    expected_literals: list[str] = field(default_factory=list)
    known_files: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path | None) -> TaskContext:
        if path is None:
            return cls()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(**data)

    @staticmethod
    def _match(path: str, patterns: list[str]) -> bool:
        p = path.lstrip("./")
        return any(fnmatch.fnmatch(p, pat) or fnmatch.fnmatch("/" + p, pat) for pat in patterns)

    def is_protected(self, path: str) -> bool:
        return self._match(path, self.protected_paths)

    def is_allowed(self, path: str) -> bool:
        return self._match(path, self.allowed_paths)

    def is_test_command(self, command: str) -> bool:
        return any(pat in command for pat in self.test_command_patterns)
