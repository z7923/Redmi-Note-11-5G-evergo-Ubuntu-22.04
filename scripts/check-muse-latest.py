#!/usr/bin/env python3
"""Mandatory pre-review gate for a Muse branch.

Compare GitHub's live branch HEAD with the commit the user asked us to review,
then optionally fetch and detach-checkout that exact commit in a clean clone.
Exit 0 only when every requested comparison matches. Secrets are never printed.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO = "z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04"


def run(command: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def fail(result: dict, code: int, message: str) -> int:
    result["ok"] = False
    result["error"] = message
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify that a Muse review target is the latest GitHub branch HEAD"
    )
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--branch", required=True)
    parser.add_argument(
        "--since",
        required=True,
        help="last reviewed commit; remote HEAD must contain a real tree diff from it",
    )
    parser.add_argument("--expected", help="commit reported by Muse/user without trusting it")
    parser.add_argument("--clone", type=Path, help="existing git clone to fetch and inspect")
    parser.add_argument(
        "--checkout",
        action="store_true",
        help="detach-checkout the exact remote HEAD in --clone (requires a clean worktree)",
    )
    args = parser.parse_args()

    if args.checkout and not args.clone:
        parser.error("--checkout requires --clone")

    result: dict[str, object] = {
        "ok": False,
        "repo": args.repo,
        "branch": args.branch,
        "since": args.since,
        "since_head": None,
        "expected": args.expected or None,
        "remote_head": None,
        "changed_files": [],
        "has_changes": False,
        "local_head_before": None,
        "local_head_after": None,
        "dirty": None,
    }

    endpoint = f"repos/{args.repo}/git/ref/heads/{args.branch}"
    remote = run(["gh", "api", endpoint, "--jq", ".object.sha"])
    if remote.returncode != 0 or not remote.stdout.strip():
        detail = (remote.stderr or remote.stdout or "gh api failed").strip().splitlines()[-1]
        return fail(result, 4, f"cannot read remote branch: {detail[:300]}")
    remote_head = remote.stdout.strip().lower()
    result["remote_head"] = remote_head

    if args.expected and remote_head != args.expected.lower():
        result["comparison"] = "expected_mismatch"
        return fail(result, 2, "GitHub branch HEAD differs from the reported review commit")

    if not args.clone:
        if args.since.lower() == remote_head:
            result["comparison"] = "no_changes"
            return fail(result, 5, "remote HEAD equals the last reviewed commit; no changes to review")
        endpoint = f"repos/{args.repo}/compare/{args.since}...{remote_head}"
        compare = run(["gh", "api", endpoint])
        if compare.returncode != 0 or not compare.stdout.strip():
            detail = (compare.stderr or compare.stdout or "gh compare failed").strip().splitlines()[-1]
            return fail(result, 4, f"cannot compare previous and current commits: {detail[:300]}")
        try:
            payload = json.loads(compare.stdout)
        except json.JSONDecodeError:
            return fail(result, 4, "GitHub compare response was not valid JSON")
        changed = [item.get("filename", "") for item in payload.get("files", []) if item.get("filename")]
        base_commit = payload.get("base_commit") or {}
        result["since_head"] = str(base_commit.get("sha") or "").lower() or None
        result["changed_files"] = changed
        result["has_changes"] = bool(changed)
        if not changed:
            result["comparison"] = "no_changes"
            return fail(result, 5, "no real file changes since the last reviewed commit")

    if args.clone:
        clone = args.clone.resolve()
        if not (clone / ".git").exists():
            return fail(result, 4, f"not a git clone: {clone}")

        status = run(["git", "-C", str(clone), "status", "--porcelain"])
        if status.returncode != 0:
            return fail(result, 4, "cannot inspect clone worktree")
        dirty = [line for line in status.stdout.splitlines() if line.strip()]
        result["dirty"] = bool(dirty)
        if dirty:
            return fail(result, 3, "clone worktree is dirty; review refuses mixed local changes")

        before = run(["git", "-C", str(clone), "rev-parse", "HEAD"])
        if before.returncode != 0:
            return fail(result, 4, "cannot read clone HEAD")
        result["local_head_before"] = before.stdout.strip().lower()

        fetch = run(
            ["git", "-C", str(clone), "fetch", "--quiet", "origin", f"refs/heads/{args.branch}"]
        )
        if fetch.returncode != 0:
            detail = (fetch.stderr or fetch.stdout or "git fetch failed").strip().splitlines()[-1]
            return fail(result, 4, f"cannot fetch remote branch: {detail[:300]}")
        fetched = run(["git", "-C", str(clone), "rev-parse", "FETCH_HEAD"])
        if fetched.returncode != 0:
            return fail(result, 4, "cannot read FETCH_HEAD")
        fetched_head = fetched.stdout.strip().lower()
        result["fetched_head"] = fetched_head
        if fetched_head != remote_head:
            return fail(result, 4, "fetched commit differs from GitHub branch HEAD")

        since = run(["git", "-C", str(clone), "rev-parse", "--verify", f"{args.since}^{{commit}}"])
        if since.returncode != 0:
            return fail(result, 4, "last reviewed commit is not available in the clone")
        since_head = since.stdout.strip().lower()
        result["since_head"] = since_head
        changed_result = run(
            ["git", "-C", str(clone), "diff", "--name-only", since_head, remote_head]
        )
        if changed_result.returncode != 0:
            return fail(result, 4, "cannot compute diff since the last reviewed commit")
        changed = [line.strip() for line in changed_result.stdout.splitlines() if line.strip()]
        result["changed_files"] = changed
        result["has_changes"] = bool(changed)
        if not changed:
            result["comparison"] = "no_changes"
            return fail(result, 5, "no real file changes since the last reviewed commit")

        if args.checkout:
            checkout = run(["git", "-C", str(clone), "checkout", "--quiet", "--detach", remote_head])
            if checkout.returncode != 0:
                detail = (checkout.stderr or checkout.stdout or "git checkout failed").strip().splitlines()[-1]
                return fail(result, 4, f"cannot checkout remote HEAD: {detail[:300]}")

        after = run(["git", "-C", str(clone), "rev-parse", "HEAD"])
        if after.returncode != 0:
            return fail(result, 4, "cannot read clone HEAD after preparation")
        result["local_head_after"] = after.stdout.strip().lower()
        if result["local_head_after"] != remote_head:
            result["comparison"] = "local_stale"
            return fail(
                result,
                2,
                "clone HEAD is stale; rerun with --checkout after confirming the remote commit",
            )

    result["comparison"] = "all_match"
    result["ok"] = True
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
