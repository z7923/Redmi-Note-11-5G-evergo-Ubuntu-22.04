#!/usr/bin/env python3
"""Read-only incremental monitor for the active DSH NEXT session.

Only user-visible prompts, final assistant text, tool descriptions and tool
results are recorded. Internal reasoning, credentials and memory injections are
not copied into the monitor log. Outputs are redacted before writing.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import zstandard as zstd

DEFAULT_HOME = Path(os.environ.get("DSH_HOME", r"D:\dsh-next-home"))
DEFAULT_DELIVERY = Path(os.environ.get("EVERGO_DELIVERY_ROOT", r"D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04"))

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"(?i)Bearer\s+[A-Za-z0-9._~+/=-]{12,}"),
    re.compile(
        r"(?i)(api[_-]?key|access[_-]?token|token|secret|password|passwd|sign)"
        r"\s*[:=]\s*([A-Za-z0-9._~+/=-]{6,})"
    ),
]
SERIAL_RE = re.compile(
    r"\b(?=[A-Z0-9-]{14,24}\b)(?=.*[A-Z])(?=.*\d)[A-Z0-9-]+\b"
)
IMEI_RE = re.compile(r"\b\d{15}\b")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def redact(text: str) -> str:
    text = str(text or "")
    for pattern in SECRET_PATTERNS:
        if pattern.groups >= 2:
            text = pattern.sub(lambda m: f"{m.group(1)}=REDACTED", text)
        else:
            text = pattern.sub("REDACTED", text)
    text = SERIAL_RE.sub("SERIAL_REDACTED", text)
    text = IMEI_RE.sub("IMEI_REDACTED", text)
    return text


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


class Monitor:
    def __init__(self, home: Path, delivery: Path, session_id: str | None, interval: float) -> None:
        self.home = home
        self.delivery = delivery
        self.requested_session = session_id
        self.interval = interval
        self.out_dir = delivery / "device-capture" / "dsh-monitor"
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.out_dir / "visible-events.jsonl"
        self.state_path = self.out_dir / "monitor-state.json"
        self.thread_path = delivery / "dashboard" / "dsh-thread.json"
        self.monitor_log = self.out_dir / "monitor.log"
        self.seen: set[str] = set()
        self.recent: list[dict] = []
        self.current_session: str | None = None
        self.current_file: Path | None = None
        self.last_signature: tuple[int, int] | None = None
        self.last_title = ""
        self.running = True
        self._load_state()

    def _load_state(self) -> None:
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            self.seen = set(state.get("seen_keys") or [])
            self.recent = list(state.get("recent") or [])[-12:]
            self.current_session = state.get("current_session")
        except (OSError, json.JSONDecodeError, TypeError):
            pass

    def _save_state(self) -> None:
        state = {
            "updated_at": utc_now(),
            "current_session": self.current_session,
            "seen_keys": sorted(self.seen)[-5000:],
            "recent": self.recent[-12:],
        }
        atomic_json(self.state_path, state)

    def _log(self, message: str) -> None:
        with self.monitor_log.open("a", encoding="utf-8") as handle:
            handle.write(f"{utc_now()} {message}\n")

    def _session_files(self) -> dict[str, Path]:
        result: dict[str, Path] = {}
        sessions_root = self.home / "sessions"
        if not sessions_root.exists():
            return result
        for path in sessions_root.rglob("session.v4.jsonl.zstd"):
            session_id = path.parent.name
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            previous = result.get(session_id)
            if previous is None or mtime > previous.stat().st_mtime:
                result[session_id] = path
        return result

    def _select_session(self) -> Path | None:
        files = self._session_files()
        if self.requested_session:
            self.current_session = self.requested_session
            self.current_file = files.get(self.requested_session)
            return self.current_file

        if not files:
            return None
        newest_id, newest_path = max(files.items(), key=lambda item: item[1].stat().st_mtime)
        if self.current_session and self.current_session in files:
            current = files[self.current_session]
            if current.stat().st_mtime + 2.0 >= newest_path.stat().st_mtime:
                self.current_file = current
                return current
        if newest_id != self.current_session:
            self._log(f"session-switch {self.current_session} -> {newest_id}")
        self.current_session = newest_id
        self.current_file = newest_path
        return newest_path

    def _title(self, session_id: str) -> str:
        cache = self.home / "storages" / "session_projcache" / "sessions" / f"{session_id}.json"
        try:
            record = json.loads(cache.read_text(encoding="utf-8")).get("record", {})
            title = record.get("rows", {}).get("title", {}).get("val")
            if isinstance(title, str) and title.strip():
                self.last_title = redact(title.strip())
        except (OSError, json.JSONDecodeError, AttributeError):
            pass
        return self.last_title

    @staticmethod
    def _decompress(path: Path) -> bytes:
        with path.open("rb") as handle:
            return zstd.ZstdDecompressor().stream_reader(handle, read_across_frames=True).read()

    def _visible_events(self, raw: bytes, session_id: str) -> list[dict]:
        events: list[dict] = []
        for line_index, line in enumerate(raw.splitlines()):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            event_type = item.get("type")
            seq = item.get("seq", line_index)
            data = item.get("data") or {}
            kind = None
            text = ""

            if event_type == "user/message":
                source = data.get("source") or {}
                if source.get("kind") == "user":
                    parts = []
                    for part in data.get("content") or []:
                        if not isinstance(part, dict):
                            continue
                        if part.get("type") == "text" and part.get("text"):
                            parts.append(str(part["text"]))
                        elif part.get("type") == "image":
                            parts.append("[图片]")
                    if parts:
                        kind, text = "user", "\n".join(parts)
            elif event_type == "assistant/message":
                message = data.get("message") or {}
                parts = []
                for part in message.get("content") or []:
                    if isinstance(part, dict) and part.get("type") == "text" and part.get("text"):
                        parts.append(str(part["text"]))
                if parts:
                    kind, text = "assistant", "\n".join(parts)
            elif event_type == "tool/call":
                arguments = data.get("arguments")
                description = ""
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except json.JSONDecodeError:
                        arguments = {}
                if isinstance(arguments, dict):
                    description = str(arguments.get("description") or arguments.get("title") or "")
                kind = "tool_call"
                text = f"{data.get('name') or 'tool'}" + (f"：{description}" if description else "")
            elif event_type == "tool/result":
                parts = []
                message = data.get("message") or {}
                for part in message.get("content") or []:
                    if isinstance(part, dict) and part.get("type") == "text" and part.get("text"):
                        parts.append(str(part["text"]))
                if parts:
                    kind = "tool_result"
                    text = "\n".join(parts)
            elif event_type in ("turn/start", "turn/end"):
                kind = event_type
                if event_type == "turn/start":
                    text = f"第 {data.get('turn', '?')} 轮开始"
                else:
                    reason = (data.get("reason") or {}).get("kind", "")
                    text = f"第 {data.get('turn', '?')} 轮结束" + (f"：{reason}" if reason else "")

            if kind:
                clean = redact(text)
                if kind == "tool_result" and len(clean) > 3000:
                    clean = clean[:1200] + "\n...[已截断]...\n" + clean[-1500:]
                events.append(
                    {
                        "key": f"{session_id}:{seq}:{event_type}:{line_index}",
                        "session_id": session_id,
                        "seq": seq,
                        "event_type": event_type,
                        "kind": kind,
                        "time": item.get("time"),
                        "observed_at": utc_now(),
                        "text": clean,
                    }
                )
        return events

    def _append_events(self, events: list[dict]) -> list[dict]:
        fresh = [event for event in events if event["key"] not in self.seen]
        if not fresh:
            return []
        with self.log_path.open("a", encoding="utf-8") as handle:
            for event in fresh:
                handle.write(json.dumps(event, ensure_ascii=False) + "\n")
                self.seen.add(event["key"])
                self.recent.append(event)
        self.recent = self.recent[-12:]
        return fresh

    @staticmethod
    def _excerpt(text: str, limit: int = 360) -> str:
        one_line = " ".join(str(text).split())
        return one_line if len(one_line) <= limit else one_line[: limit - 1] + "…"

    def _write_thread(self, fresh: list[dict], idle: bool = False) -> None:
        session_id = self.current_session or "-"
        title = self._title(session_id) if session_id != "-" else ""
        visible = [event for event in self.recent if event.get("kind") in ("user", "assistant", "tool_call")]
        latest = visible[-1] if visible else None
        current = "暂无可见消息"
        if latest:
            labels = {"user": "用户", "assistant": "DSH", "tool_call": "工具"}
            current = f"{labels.get(latest['kind'], latest['kind'])}：{self._excerpt(latest.get('text', ''))}"
        items = []
        for event in visible[-7:]:
            labels = {"user": "用户", "assistant": "DSH", "tool_call": "工具"}
            items.append(f"{labels.get(event['kind'], event['kind'])}：{self._excerpt(event.get('text', ''), 240)}")
        thread = {
            "name": "DSH 当前会话",
            "status": "idle" if idle else "running",
            "label": "已连接·等待输入" if idle else "实时监控中",
            "task": f"{session_id} · {title or '未命名会话'}",
            "current": current,
            "updated_at": utc_now(),
            "items": items,
            "next": ["只读监控中；等待 DSH 下一条可见输出"] if not fresh else [],
            "blockers": [],
            "source_file": str(self.current_file) if self.current_file else "-",
            "visible_log": str(self.log_path),
        }
        atomic_json(self.thread_path, thread)

    def poll_once(self) -> None:
        path = self._select_session()
        if path is None:
            self._write_thread([], idle=True)
            return
        stat = path.stat()
        signature = (stat.st_mtime_ns, stat.st_size)
        fresh: list[dict] = []
        if signature != self.last_signature:
            try:
                raw = self._decompress(path)
                events = self._visible_events(raw, self.current_session or path.parent.name)
                fresh = self._append_events(events)
                self.last_signature = signature
                if fresh:
                    self._log(f"new-events session={self.current_session} count={len(fresh)} seq={fresh[-1]['seq']}")
            except (OSError, zstd.ZstdError, json.JSONDecodeError) as exc:
                self._log(f"read-retry {type(exc).__name__}: {exc}")
                self._write_thread([], idle=True)
                return
        idle = time.time() - stat.st_mtime > 60
        self._write_thread(fresh, idle=idle)
        self._save_state()

    def run(self) -> None:
        def stop(_signum, _frame):
            self.running = False

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        self._log(f"monitor-start home={self.home} interval={self.interval}")
        while self.running:
            try:
                self.poll_once()
            except Exception as exc:  # Keep the read-only monitor alive.
                self._log(f"poll-error {type(exc).__name__}: {exc}")
            time.sleep(max(0.25, self.interval))
        self._log("monitor-stop")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", type=Path, default=DEFAULT_HOME)
    parser.add_argument("--delivery-root", type=Path, default=DEFAULT_DELIVERY)
    parser.add_argument("--session", help="explicit DSH session id; default tracks newest active session")
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    monitor = Monitor(args.home, args.delivery_root, args.session, args.interval)
    if args.once:
        monitor.poll_once()
        return 0
    monitor.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
