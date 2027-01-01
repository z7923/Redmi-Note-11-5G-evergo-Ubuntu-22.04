#!/usr/bin/env python3
"""Regenerate MANIFEST.sha256 for reviewable, text-only project files."""

from __future__ import annotations

import hashlib
import pathlib
import subprocess


ROOT = pathlib.Path(__file__).resolve().parents[1]

TOP_FILES = {
    ".env.example",
    ".gitignore",
    "CODEX_REVIEW.md",
    "CURRENT_STATUS_FOR_MUSE.md",
    "DECISIONS.md",
    "MUSE_INBOX.md",
    "MUSE_OUTBOX.md",
    "README.md",
    "STATUS.md",
    "TASKS.md",
}

DIR_RULES = {
    ".github/workflows": {".yml", ".yaml"},
    "artifacts": {".md"},
    "config": {".conf", ".json", ".sh"},
    "dashboard": {".cmd", ".css", ".html", ".js", ".json"},
    "diagnostics": {".c", ".md"},
    "deliverables/tools/remote-monitor": {".py", ".service", ".vbs"},
    "docs": {".md"},
    "legacy": {".json", ".md", ".patch", ".py", ".sh", ".txt", ".yaml", ".yml"},
    "logs": {".md"},
    "recovery": {".md", ".ps1"},
    "review": {".csv", ".json", ".md", ".txt"},
    "rom-analysis": {".config", ".md", ".py", ".txt"},
    "scripts": {".ps1", ".py", ".sh"},
    "source": {".json", ".md", ".txt"},
    "upstream": {".md"},
}

SKIP_PARTS = {"__pycache__", "review/test-results"}


def allowed(relative: pathlib.Path) -> bool:
    rel = relative.as_posix()
    if rel in {"dashboard/ci-cache.json", "dashboard/dsh-thread.json"}:
        return False
    if any(part in rel for part in SKIP_PARTS):
        return False
    if ".local-conflict" in rel or ".range.tmp" in rel:
        return False
    for prefix, suffixes in DIR_RULES.items():
        if rel.startswith(prefix + "/") and relative.suffix.lower() in suffixes:
            return True
    return False


def canonical_bytes(path: pathlib.Path) -> bytes:
    if (ROOT / ".git").exists():
        rel = path.relative_to(ROOT).as_posix()
        proc = subprocess.run(
            ["git", "-C", str(ROOT), "show", f":{rel}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if proc.returncode == 0:
            return proc.stdout
    return path.read_bytes()


def main() -> None:
    paths: set[pathlib.Path] = set()
    for name in TOP_FILES:
        path = ROOT / name
        if path.is_file():
            paths.add(path)
    for prefix in DIR_RULES:
        base = ROOT / prefix
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.is_file():
                relative = path.relative_to(ROOT)
                if allowed(relative):
                    paths.add(path)

    lines = []
    total_bytes = 0
    for path in sorted(paths, key=lambda item: item.relative_to(ROOT).as_posix()):
        data = canonical_bytes(path)
        total_bytes += len(data)
        lines.append(f"{hashlib.sha256(data).hexdigest()} {len(data)} {path.relative_to(ROOT).as_posix()}")
    (ROOT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"manifest_entries={len(lines)} total_bytes={total_bytes}")


if __name__ == "__main__":
    main()
