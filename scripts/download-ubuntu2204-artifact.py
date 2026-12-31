#!/usr/bin/env python3
"""Resume the successful Ubuntu 22.04 Tianma Actions artifact without printing tokens."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

DEFAULT_URL = (
    "https://api.github.com/repos/z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04/"
    "actions/artifacts/18069286840/zip"
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()
    token_result = subprocess.run(
        ["gh", "auth", "token"], capture_output=True, text=True, check=True
    )
    token = token_result.stdout.strip()
    if not token:
        raise SystemExit("gh auth token is empty")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    log = args.log.open("a", encoding="utf-8") if args.log else subprocess.DEVNULL
    config = f'header = "Authorization: Bearer {token}"\n'.encode()
    try:
        process = subprocess.Popen(
            [
                "curl.exe",
                "-K",
                "-",
                "-L",
                "-C",
                "-",
                "--fail",
                "--retry",
                "20",
                "--retry-delay",
                "3",
                "--retry-all-errors",
                "--output",
                str(args.output),
                args.url,
            ],
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=log,
        )
        assert process.stdin is not None
        process.stdin.write(config)
        process.stdin.close()
        return process.wait()
    finally:
        if args.log:
            log.close()


if __name__ == "__main__":
    raise SystemExit(main())
