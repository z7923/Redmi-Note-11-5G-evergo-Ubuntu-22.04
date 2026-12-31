#!/usr/bin/env python3
"""Authoritative task-progress state for Redmi-Note-11-5G-evergo-Ubuntu-22.04.

Single source of truth: PROGRESS.json (atomic tmp+rename under flock) plus
events.ndjson (rotated, last 500). The space mirrors the same model in its
DB via updateProgress/progressHeartbeat/checkProgress; TASKS.md and the UI
are derived views, never independent progress sources.

Execution vs acceptance are separate:
  executed_units  work actually done and submitted
  accepted_units  work the user reviewed and accepted (needs a record)
A waiting_review task may be 100% executed but 0% accepted; only an explicit
user acceptance record lets accepted_units rise or the task become done.

Every task belongs to exactly one stage (0..5). Stage execution progress =
sum(executed)/sum(total) over that stage's tasks; project execution =
stage weights (10/20/20/20/15/15) applied to stage fractions. A stage with
no planned units is "尚未规划" (null), not a computed 0%.

Code-level activities (schema v3): every read/edit/patch/compile/test is
recorded as a structured code_activity (repo/branch/commit/file/symbol/
lines/operation/state/units/diff/patch/test/exit code/timestamps) at the
moment it happens, via `code` or automatically via `wrap --file ...`.
Reading unknown code has total_units=0 (indeterminate, no fake percent);
edit percentages come only from planned units/hunks. Code progress never
feeds task/stage/project percentages.

Usage:
  progress.py start TASK-0006 --stage 1 --summary "..." --priority 高 \
      --total-units 8 --step "第一步"
  progress.py code --activity-id a1 --operation read --file build.sh \
      --symbol-type function --symbol build_rootfs --lines 120-280 \
      --state running --message "正在读取 build.sh 第 120–280 行"
  progress.py code --activity-id a1 --operation edit --file build.sh \
      --symbol build_rootfs --state done --total-units 3 --done-units 3 \
      --diff-added 12 --diff-removed 4 --snippet-file /tmp/hunk.diff
  progress.py step --done 3 --step "下一步" [--file path] [--message "..."]
  progress.py heartbeat [--message "..."]
  progress.py event --kind test --message "自测通过"
  progress.py block --reason "等待手机连接"
  progress.py fail --reason "构建失败：<摘要>"
  progress.py submit-review            # executed work submitted, not accepted
  progress.py accept --record "用户审查通过" [--units N]
  progress.py reject --reason "打回：需补 X"
  progress.py move-stage --stage 2 --reason "..."
  progress.py wrap --label "构建" -- <command...>
  progress.py check                    # consistency validation
  progress.py show

State dir: $EVERGO_PROGRESS_DIR or cwd. Sensitive values are redacted
before writing. Percentages are never advanced by a timer.
"""
import argparse
try:
    import fcntl
except ImportError:
    fcntl = None
try:
    import msvcrt
except ImportError:
    msvcrt = None
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

SCHEMA_VERSION = 3
PROJECT = "Redmi-Note-11-5G-evergo-Ubuntu-22.04"
STAGE_WEIGHTS = [10, 20, 20, 20, 15, 15]
EVENT_CAP = 500
HEARTBEAT_STALE_SECONDS = 90
STATES = {"pending", "running", "blocked", "failed", "waiting_review",
          "done", "waiting_user", "waiting_device", "cancelled"}
CODE_OPERATIONS = {"locate", "read", "edit", "apply_patch", "generate",
                   "compile", "static_check", "test", "rollback"}
CODE_STATES = {"pending", "running", "blocked", "failed",
               "waiting_review", "done"}
CODE_ACTIVITY_CAP = 200
# Residual UI label that must never reappear in summaries/state (built
# dynamically so this checker itself does not reintroduce the string).
RESIDUAL = "深浅色" + "跟随" + ")"

REDACTIONS = [
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|token|password|passwd|secret)\b\s*[:=]\s*\S+"),
     r"\1=<REDACTED>"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+"), "Bearer <REDACTED>"),
    (re.compile(r"\b\d{15}\b"), "<IMEI-REDACTED>"),
    (re.compile(r"\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b"), "<MAC-REDACTED>"),
    (re.compile(r"(?i)\b(serial|serialno|ro\.serialno)\b\s*[:=]\s*\S+"), r"\1=<REDACTED>"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
     "<PRIVATE-KEY-REDACTED>"),
    (re.compile(r"\b(ghp|gho|github_pat|sk|AKIA)[A-Za-z0-9_\-]{12,}\b"), "<TOKEN-REDACTED>"),
    (re.compile(r"(?<![\w/])/(?:home|Users)/[^/\s]+/"), "<HOME>/"),
]


def redact(text):
    if not isinstance(text, str):
        return text
    for pat, repl in REDACTIONS:
        text = pat.sub(repl, text)
    return text


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def state_dir():
    return os.environ.get("EVERGO_PROGRESS_DIR") or os.getcwd()


def paths():
    d = state_dir()
    return os.path.join(d, "PROGRESS.json"), os.path.join(d, "events.ndjson")


class Locked:
    def __enter__(self):
        os.makedirs(state_dir(), exist_ok=True)
        self.fh = open(os.path.join(state_dir(), ".progress.lock"), "a+b")
        if fcntl is not None:
            fcntl.flock(self.fh, fcntl.LOCK_EX)
        elif msvcrt is not None:
            self.fh.seek(0); self.fh.write(b"0"); self.fh.flush(); self.fh.seek(0)
            msvcrt.locking(self.fh.fileno(), msvcrt.LK_LOCK, 1)
        return self

    def __exit__(self, *exc):
        try:
            if fcntl is not None:
                fcntl.flock(self.fh, fcntl.LOCK_UN)
            elif msvcrt is not None:
                self.fh.seek(0); msvcrt.locking(self.fh.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            self.fh.close()


def load():
    p, _ = paths()
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def save(state):
    p, _ = paths()
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, p)


def append_event(kind, message, state=None):
    _, ep = paths()
    event = {"at": now_iso(), "kind": kind, "message": redact(message)[:500],
             "task_id": (state or {}).get("task_id", "")}
    try:
        lines = open(ep, encoding="utf-8").read().splitlines()
    except OSError:
        lines = []
    lines.append(json.dumps(event, ensure_ascii=False))
    lines = lines[-EVENT_CAP:]
    tmp = ep + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(tmp, ep)
    if state is not None:
        state["recent_events"] = [json.loads(x) for x in lines[-30:]]
    return event


def frac(done, total):
    return round(done / total, 4) if total > 0 else None


def compute(state):
    tasks = state.get("tasks") or {}
    stages = []
    for num, weight in enumerate(STAGE_WEIGHTS):
        rows = [t for t in tasks.values() if t.get("stage") == num
                and t.get("state") != "cancelled"]
        total = sum(t.get("total_units", 0) for t in rows)
        executed = sum(t.get("executed_units", 0) for t in rows)
        accepted = sum(t.get("accepted_units", 0) for t in rows)
        stages.append({"num": num, "weight": weight, "task_count": len(rows),
                       "total_units": total, "executed_units": executed,
                       "accepted_units": accepted,
                       "execution_progress": frac(executed, total),
                       "acceptance_progress": frac(accepted, total)})
    state["planned_weight"] = sum(s["weight"] for s in stages
                                   if s["total_units"] > 0)
    state["project_execution_progress"] = round(
        sum(s["weight"] * (s["execution_progress"] or 0) for s in stages) / 100, 4)
    state["project_acceptance_progress"] = round(
        sum(s["weight"] * (s["acceptance_progress"] or 0) for s in stages) / 100, 4)
    cur = tasks.get(state.get("task_id", ""), {})
    state["overall_progress"] = frac(cur.get("executed_units", 0),
                                     cur.get("total_units", 0))
    state["acceptance_progress"] = frac(cur.get("accepted_units", 0),
                                        cur.get("total_units", 0))
    stage = stages[cur["stage"]] if cur.get("stage") is not None else None
    state["phase_progress"] = stage["execution_progress"] if stage else None
    state["phase_acceptance_progress"] = \
        stage["acceptance_progress"] if stage else None
    state["stages"] = stages
    acts = [a for a in (state.get("code_activities") or [])
            if a.get("task_id") == state.get("task_id")]
    state["code_summary"] = {
        "files": len({a.get("file_path") for a in acts if a.get("file_path")}),
        "symbols": len({(a.get("file_path"), a.get("symbol_name"))
                        for a in acts if a.get("symbol_name")}),
        "hunks": sum(1 for a in acts if a.get("symbol_type") == "hunk"
                     or "@@" in (a.get("snippet") or "")),
        "diff_added": sum(a.get("diff_added", 0) for a in acts),
        "diff_removed": sum(a.get("diff_removed", 0) for a in acts),
        "completed_units": sum(a.get("completed_units", 0) for a in acts),
        "total_units": sum(a.get("total_units", 0) for a in acts),
        "running": sum(1 for a in acts if a.get("state") == "running"),
    }
    hist = state.get("unit_history") or []
    state["eta_seconds"] = None
    state["eta_basis"] = ""
    if state.get("state") == "running" and len(hist) >= 2:
        span = hist[-1]["at_epoch"] - hist[0]["at_epoch"]
        gained = hist[-1]["completed_units"] - hist[0]["completed_units"]
        remaining = cur.get("total_units", 0) - cur.get("executed_units", 0)
        if span > 0 and gained > 0 and remaining > 0:
            state["eta_seconds"] = round(span / gained * remaining)
            state["eta_basis"] = f"基于 {len(hist)} 次真实单元推进记录的平均耗时"
    return state


def validate(state):
    problems = []
    tasks = state.get("tasks") or {}
    if sum(STAGE_WEIGHTS) != 100:
        problems.append("阶段权重之和不为 100")
    for tid, t in tasks.items():
        stage = t.get("stage")
        if stage is None or not (0 <= stage <= 5):
            problems.append(f"{tid}: 未关联到唯一阶段（stage={stage}）")
        total = t.get("total_units", 0)
        executed = t.get("executed_units", 0)
        accepted = t.get("accepted_units", 0)
        if total > 0 and not (0 <= executed <= total):
            problems.append(f"{tid}: executed_units={executed} 超出 total_units={total}")
        if accepted > executed:
            problems.append(f"{tid}: accepted_units={accepted} > executed_units={executed}")
        if t.get("state") == "waiting_review" and accepted > 0 \
                and not t.get("acceptance_record"):
            problems.append(f"{tid}: 待审查但验收数>0 且无用户批准记录")
        if t.get("state") == "done" and not t.get("acceptance_record"):
            problems.append(f"{tid}: 已完成但无用户验收记录")
        if t.get("state") == "done" and total > 0 and accepted < total:
            problems.append(f"{tid}: 已完成但 accepted_units={accepted} < total_units={total}")
        if t.get("state") == "blocked" and total > 0 and executed >= total \
                and t.get("blockers"):
            problems.append(f"{tid}: 阻塞且仍有 blocker，却显示执行 100%")
        step_total = t.get("step_total_units", 0)
        step_done = t.get("step_completed_units", 0)
        if step_total > 0 and not (0 <= step_done <= step_total):
            problems.append(f"{tid}: 子步骤进度超出 0–100%")
        if t.get("state") not in STATES:
            problems.append(f"{tid}: 未知状态 {t.get('state')}")
    for tid, t in tasks.items():
        if RESIDUAL in (t.get("summary") or "") or RESIDUAL in (t.get("summary") or "").replace("）", ")"):
            problems.append(f"{tid}: 摘要含已清理的残留界面文字")
    seen_ids = set()
    for a in state.get("code_activities") or []:
        aid = a.get("activity_id", "")
        if not aid or aid in seen_ids:
            problems.append(f"code_activity id 重复或为空: {aid!r}")
        seen_ids.add(aid)
        if a.get("task_id") not in tasks:
            problems.append(f"{aid}: task_id 不在权威任务表中")
        if a.get("operation") not in CODE_OPERATIONS:
            problems.append(f"{aid}: 未知 operation {a.get('operation')}")
        if a.get("state") not in CODE_STATES:
            problems.append(f"{aid}: 未知 state {a.get('state')}")
        total = a.get("total_units", 0); done = a.get("completed_units", 0)
        if not (0 <= done <= max(total, 0)) or (total == 0 and done != 0):
            problems.append(f"{aid}: completed_units={done} 超出 total_units={total}")
        if a.get("diff_added", 0) < 0 or a.get("diff_removed", 0) < 0:
            problems.append(f"{aid}: diff 行数为负")
        ls, le = a.get("line_start"), a.get("line_end")
        if ls is not None and le is not None and not (1 <= ls <= le):
            problems.append(f"{aid}: 行号范围无效 {ls}-{le}")
        task_state = tasks.get(a.get("task_id"), {}).get("state")
        if task_state == "waiting_review" and a.get("state") == "running":
            problems.append(f"{aid}: 任务等待审查但代码活动仍在 running")
        if a.get("state") == "done" and total > 0 and done < total:
            problems.append(f"{aid}: 已完成但单元 {done}/{total}")
    cur_id = state.get("task_id", "")
    if cur_id and cur_id not in tasks:
        problems.append(f"当前任务 {cur_id} 不在权威任务表中")
    if cur_id in tasks and state.get("state") != tasks[cur_id].get("state"):
        problems.append(f"当前任务状态不一致：state={state.get('state')} "
                        f"vs tasks[{cur_id}]={tasks[cur_id].get('state')}")
    return problems


def touch(state):
    state["updated_at"] = now_iso()
    state["heartbeat_at"] = state["updated_at"]


def sync_current(state):
    cur = (state.get("tasks") or {}).get(state.get("task_id", ""))
    if cur:
        state.update({
            "summary": cur.get("summary", ""), "priority": cur.get("priority", "中"),
            "state": cur.get("state", "pending"), "phase": f"阶段{cur.get('stage')}",
            "stage": cur.get("stage"),
            "completed_units": cur.get("executed_units", 0),
            "executed_units": cur.get("executed_units", 0),
            "accepted_units": cur.get("accepted_units", 0),
            "total_units": cur.get("total_units", 0),
            "blockers": cur.get("blockers", []),
            "acceptance_record": cur.get("acceptance_record", ""),
        })
    return state


def mutate(fn, event_kind=None, event_message=None):
    with Locked():
        state = load()
        if state is None:
            print("error: no PROGRESS.json; run `progress.py start` first",
                  file=sys.stderr)
            return 1
        fn(state)
        sync_current(state)
        touch(state)
        if event_kind:
            append_event(event_kind,
                         event_message or state.get("current_message", ""), state)
        problems = validate(state)
        state["anomalies"] = problems
        save(compute(state))
        if problems:
            print("进度数据异常：" + "；".join(problems), file=sys.stderr)
            return 1
    return 0


def cur_task(state):
    return state["tasks"][state["task_id"]]


def cmd_start(args):
    with Locked():
        state = load() or {
            "schema_version": SCHEMA_VERSION, "project": PROJECT, "tasks": {},
            "task_id": "", "state": "pending", "current_step": "",
            "current_message": "", "step_completed_units": 0,
            "step_total_units": 0, "started_at": now_iso(),
            "updated_at": now_iso(), "heartbeat_at": now_iso(),
            "revision": 1, "revision_reason": "",
            "tests": {"current_target": "", "passed": 0, "failed": 0,
                      "skipped": 0, "pending": 0},
            "artifacts": [], "recent_files": [], "recent_events": [],
            "unit_history": [], "resources": None,
            "code_activities": [],
        }
        state["schema_version"] = SCHEMA_VERSION
        state["task_id"] = args.task_id
        state["started_at"] = now_iso()
        state["current_step"] = redact(args.step or "")
        state["step_total_units"] = args.step_total_units or 0
        state["step_completed_units"] = 0
        state["unit_history"] = []
        state["tasks"][args.task_id] = {
            "summary": redact(args.summary or ""), "priority": args.priority,
            "state": "running", "stage": args.stage,
            "total_units": args.total_units or 0, "executed_units": 0,
            "accepted_units": 0, "acceptance_record": "", "blockers": [],
            "step_completed_units": 0,
            "step_total_units": args.step_total_units or 0,
        }
        sync_current(state)
        touch(state)
        append_event("task_started", f"{args.task_id} 开始：{args.summary}", state)
        state["anomalies"] = validate(state)
        save(compute(state))
    print(f"started {args.task_id} stage={args.stage} total_units={args.total_units}")
    return 0


def cmd_step(args):
    def fn(state):
        t = cur_task(state)
        if args.total_units is not None and args.total_units != t["total_units"]:
            state["revision"] = state.get("revision", 1) + 1
            state["revision_reason"] = redact(args.revision_reason or "计划单元数变更")
            t["total_units"] = args.total_units
        if args.done is not None:
            if args.done < t["executed_units"] and not args.revision_reason:
                raise SystemExit("error: progress moved backwards; pass --revision-reason")
            if args.done > t["executed_units"]:
                state.setdefault("unit_history", []).append(
                    {"at_epoch": time.time(), "completed_units": args.done})
            t["executed_units"] = args.done
        if args.step:
            state["current_step"] = redact(args.step)
        if args.message:
            state["current_message"] = redact(args.message)
        if args.file:
            state["recent_files"] = ([redact(args.file)]
                                     + state.get("recent_files", []))[:10]
        t["state"] = "running"
        t["blockers"] = []
    rc = mutate(fn, "step", args.message or args.step or "步骤推进")
    if rc == 0:
        s = load()
        print(f"executed {s['executed_units']}/{s['total_units']} "
              f"task={s['overall_progress']} stage={s['phase_progress']} "
              f"project={s['project_execution_progress']}")
    return rc


def cmd_heartbeat(args):
    def fn(state):
        if args.message:
            state["current_message"] = redact(args.message)
    return mutate(fn)


def cmd_event(args):
    return mutate(lambda s: None, args.kind, args.message)


def transition_activities(state, from_states, to_state):
    for a in state.get("code_activities") or []:
        if a.get("task_id") == state.get("task_id") and a.get("state") in from_states:
            a["state"] = to_state
            a["updated_at"] = now_iso()
            if to_state == "done":
                a["completed_at"] = a["updated_at"]


def cmd_block(args):
    def fn(state):
        transition_activities(state, {"running"}, "blocked")
        t = cur_task(state)
        t["state"] = "blocked"
        t["blockers"] = [redact(args.reason)]
        state["current_message"] = redact(args.reason)
    return mutate(fn, "blocked", args.reason)


def cmd_fail(args):
    def fn(state):
        transition_activities(state, {"running"}, "failed")
        t = cur_task(state)
        t["state"] = "failed"
        t["blockers"] = [redact(args.reason)]
        state["current_message"] = redact(args.reason)
    return mutate(fn, "error", args.reason)


def cmd_submit_review(args):
    def fn(state):
        # Freeze at the last submitted hunk; no editing animation in review.
        transition_activities(state, {"running", "blocked"}, "waiting_review")
        t = cur_task(state)
        t["state"] = "waiting_review"
        t["blockers"] = []
        state["current_step"] = "等待用户审查提交结果"
        state["current_message"] = "执行成果已提交，尚未验收"
    return mutate(fn, "task_finished", "提交审查（尚未验收）")


def cmd_accept(args):
    def fn(state):
        t = cur_task(state)
        units = args.units if args.units is not None else t["executed_units"]
        if units > t["executed_units"]:
            raise SystemExit("error: accepted cannot exceed executed")
        t["accepted_units"] = units
        t["acceptance_record"] = redact(args.record)
        if t["total_units"] > 0 and units >= t["total_units"]:
            transition_activities(state, {"waiting_review", "running"}, "done")
            t["state"] = "done"
            state["current_step"] = "已验收完成"
        state["current_message"] = f"用户验收记录：{args.record}"
    return mutate(fn, "info", f"用户验收：{args.record}")


def cmd_reject(args):
    def fn(state):
        # Rejected: submitted hunks become editable again (running) so the
        # panel shows continued modification, executed work retained.
        transition_activities(state, {"waiting_review"}, "running")
        t = cur_task(state)
        t["state"] = "running"
        state["current_step"] = redact(args.reason)
        state["current_message"] = redact(f"验收打回：{args.reason}")
    return mutate(fn, "info", f"验收打回：{args.reason}")


def cmd_move_stage(args):
    def fn(state):
        t = cur_task(state)
        state["revision"] = state.get("revision", 1) + 1
        state["revision_reason"] = redact(
            args.reason or f"任务由阶段{t['stage']}移动到阶段{args.stage}")
        t["stage"] = args.stage
    return mutate(fn, "info", f"任务移动到阶段{args.stage}")


OP_LABEL = {"locate": "定位", "read": "读取", "edit": "修改",
            "apply_patch": "应用补丁", "generate": "生成文件",
            "compile": "编译", "static_check": "静态检查",
            "test": "测试", "rollback": "回滚"}


def upsert_activity(state, fields):
    acts = state.setdefault("code_activities", [])
    now = now_iso()
    existing = next((a for a in acts
                     if a.get("activity_id") == fields["activity_id"]), None)
    if existing is None:
        existing = {"activity_id": fields["activity_id"],
                    "task_id": state.get("task_id", ""), "repo": "",
                    "repo_url": "", "branch": "", "commit": "",
                    "worktree_clean": None, "file_path": "", "language": "",
                    "symbol_type": "", "symbol_name": "", "line_start": None,
                    "line_end": None, "operation": "read", "state": "running",
                    "current_message": "", "total_units": 0,
                    "completed_units": 0, "diff_added": 0, "diff_removed": 0,
                    "patch_path": "", "test_command": "", "exit_code": None,
                    "error_summary": "", "artifact_path": "", "snippet": "",
                    "started_at": now, "updated_at": now, "completed_at": None}
        acts.append(existing)
    for key, value in fields.items():
        if value is not None and value != "":
            existing[key] = redact(value) if isinstance(value, str) else value
    existing["updated_at"] = now
    if existing["state"] == "done" and not existing.get("completed_at"):
        existing["completed_at"] = now
    if existing["state"] == "running":
        existing["completed_at"] = None
    state["code_activities"] = acts[-CODE_ACTIVITY_CAP:]
    if existing.get("file_path"):
        state["recent_files"] = ([existing["file_path"]]
                                 + [f for f in state.get("recent_files", [])
                                    if f != existing["file_path"]])[:10]
    return existing


def activity_event_message(a):
    where = a.get("file_path") or a.get("repo") or ""
    sym = f" {a['symbol_name']}" if a.get("symbol_name") else ""
    lines = ""
    if a.get("line_start"):
        lines = f" 第 {a['line_start']}–{a.get('line_end') or a['line_start']} 行"
    state_zh = {"running": "中", "done": "完成", "failed": "失败",
                "blocked": "阻塞", "waiting_review": "等待审查",
                "pending": "待处理"}.get(a.get("state"), a.get("state"))
    return (f"{OP_LABEL.get(a.get('operation'), a.get('operation'))}"
            f"{state_zh}：{where}{sym}{lines}")


def cmd_code(args):
    snippet = args.snippet or ""
    if args.snippet_file:
        with open(args.snippet_file, encoding="utf-8") as fh:
            snippet = fh.read()
    line_start = line_end = None
    if args.lines:
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", args.lines)
        if not m:
            print("error: --lines must be N or N-M", file=sys.stderr)
            return 2
        line_start = int(m.group(1))
        line_end = int(m.group(2) or m.group(1))
    holder = {}

    def fn(state):
        if cur_task(state)["state"] == "waiting_review" and args.state == "running":
            raise SystemExit("error: task is waiting_review; reject first "
                             "before resuming code edits")
        a = upsert_activity(state, {
            "activity_id": args.activity_id, "repo": args.repo,
            "repo_url": args.repo_url, "branch": args.branch,
            "commit": args.commit,
            "worktree_clean": (None if args.worktree_clean is None
                               else args.worktree_clean == "yes"),
            "file_path": args.file, "language": args.language,
            "symbol_type": args.symbol_type, "symbol_name": args.symbol,
            "line_start": line_start, "line_end": line_end,
            "operation": args.operation, "state": args.state,
            "current_message": args.message,
            "total_units": args.total_units,
            "completed_units": args.done_units,
            "diff_added": args.diff_added, "diff_removed": args.diff_removed,
            "patch_path": args.patch_path, "test_command": args.test_command,
            "exit_code": args.exit_code, "error_summary": args.error_summary,
            "artifact_path": args.artifact_path,
            "snippet": snippet[:20000] if snippet else None,
        })
        holder["a"] = dict(a)
        if args.message:
            state["current_message"] = redact(args.message)
    event_msg = args.message or (
        f"{OP_LABEL[args.operation]}"
        f"{'中' if args.state == 'running' else ''}：{args.file or args.repo}"
        + (f" {args.symbol}" if args.symbol else "")
        + (f" 第 {line_start}–{line_end} 行" if line_start else ""))
    rc = mutate(fn, f"code_{args.operation}", event_msg)
    if rc == 0 and holder.get("a"):
        a = holder["a"]
        print(activity_event_message(a)
              + f" units={a['completed_units']}/{a['total_units']}"
              + f" +{a['diff_added']}/-{a['diff_removed']}")
    return rc


def cmd_wrap(args):
    label = redact(args.label)
    activity_id = args.activity_id or f"wrap-{int(time.time())}"

    def begin(state):
        cur_task(state)["state"] = "running"
        state["current_step"] = label
        state["current_message"] = f"执行中：{label}"
        if args.file or args.operation:
            upsert_activity(state, {
                "activity_id": activity_id, "repo": args.repo,
                "branch": args.branch, "commit": args.commit,
                "file_path": args.file, "language": args.language,
                "symbol_type": args.symbol_type, "symbol_name": args.symbol,
                "operation": args.operation or "compile", "state": "running",
                "current_message": label,
                "test_command": " ".join(args.command),
                "total_units": args.total_units,
                "completed_units": 0,
            })
    mutate(begin, "command_started", f"开始：{label}")
    stop = threading.Event()

    def beat():
        while not stop.wait(15):
            mutate(lambda s: None)

    threading.Thread(target=beat, daemon=True).start()
    started = time.time()
    proc = subprocess.run(args.command, capture_output=True, text=True)
    stop.set()
    elapsed = round(time.time() - started, 1)
    if proc.returncode == 0:
        def finish_ok(state):
            state["current_message"] = f"完成：{label}（{elapsed}s）"
            if args.file or args.operation:
                upsert_activity(state, {
                    "activity_id": activity_id, "state": "done",
                    "exit_code": 0,
                    "completed_units": args.total_units,
                    "artifact_path": args.artifact_path,
                })
        mutate(finish_ok,
               "command_finished", f"完成：{label}，耗时 {elapsed}s，退出码 0")
    else:
        tail = redact("\n".join((proc.stderr or proc.stdout).splitlines()[-5:]))[:500]

        def fail(state):
            if args.file or args.operation:
                upsert_activity(state, {
                    "activity_id": activity_id, "state": "failed",
                    "exit_code": proc.returncode, "error_summary": tail,
                })
            t = cur_task(state)
            t["state"] = "failed"
            t["blockers"] = [f"{label} 退出码 {proc.returncode}"]
            state["current_message"] = tail
        mutate(fail, "error",
               f"失败：{label}，耗时 {elapsed}s，退出码 {proc.returncode}：{tail}")
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    return proc.returncode


def cmd_check(_args):
    state = load()
    if state is None:
        print("进度数据异常：无 PROGRESS.json")
        return 1
    compute(state)
    problems = validate(state)
    counts = {}
    for t in (state.get("tasks") or {}).values():
        counts[t.get("state")] = counts.get(t.get("state"), 0) + 1
    print(f"tasks={len(state.get('tasks') or {})} counts={counts}")
    for s in state["stages"]:
        label = ("尚未规划" if s["execution_progress"] is None
                 else f"执行{s['execution_progress']:.0%} "
                      f"验收{s['acceptance_progress']:.0%}")
        print(f"阶段{s['num']} 权重{s['weight']} 任务{s['task_count']} "
              f"单元{s['executed_units']}/{s['total_units']} {label}")
    cs = state.get("code_summary") or {}
    print(f"代码活动 文件{cs.get('files', 0)} 符号{cs.get('symbols', 0)} "
          f"hunk{cs.get('hunks', 0)} +{cs.get('diff_added', 0)}/"
          f"-{cs.get('diff_removed', 0)} 单元{cs.get('completed_units', 0)}/"
          f"{cs.get('total_units', 0)} 运行中{cs.get('running', 0)}")
    print(f"项目执行{state['project_execution_progress']:.1%} "
          f"项目验收{state['project_acceptance_progress']:.1%} "
          f"已规划权重{state['planned_weight']}/100")
    if problems:
        print("进度数据异常：")
        for p in problems:
            print(" -", p)
        return 1
    print("一致性校验通过")
    return 0


def cmd_show(_args):
    state = load()
    if state is None:
        print("no PROGRESS.json (no task has reported progress yet)")
        return 1
    print(json.dumps(compute(state), ensure_ascii=False, indent=2))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("start"); p.add_argument("task_id")
    p.add_argument("--stage", type=int, required=True, choices=range(6))
    p.add_argument("--summary", default=""); p.add_argument("--priority", default="中")
    p.add_argument("--step", default="")
    p.add_argument("--total-units", type=int, default=0)
    p.add_argument("--step-total-units", type=int, default=0)
    p.set_defaults(fn=cmd_start)
    p = sub.add_parser("step")
    p.add_argument("--done", type=int); p.add_argument("--step", default="")
    p.add_argument("--message", default=""); p.add_argument("--file", default="")
    p.add_argument("--total-units", type=int)
    p.add_argument("--revision-reason", default="")
    p.set_defaults(fn=cmd_step)
    p = sub.add_parser("heartbeat"); p.add_argument("--message", default="")
    p.set_defaults(fn=cmd_heartbeat)
    p = sub.add_parser("event"); p.add_argument("--kind", default="info")
    p.add_argument("--message", required=True); p.set_defaults(fn=cmd_event)
    p = sub.add_parser("block"); p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_block)
    p = sub.add_parser("fail"); p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_fail)
    p = sub.add_parser("submit-review"); p.set_defaults(fn=cmd_submit_review)
    p = sub.add_parser("accept"); p.add_argument("--record", required=True)
    p.add_argument("--units", type=int); p.set_defaults(fn=cmd_accept)
    p = sub.add_parser("reject"); p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_reject)
    p = sub.add_parser("move-stage")
    p.add_argument("--stage", type=int, required=True, choices=range(6))
    p.add_argument("--reason", default=""); p.set_defaults(fn=cmd_move_stage)
    p = sub.add_parser("code")
    p.add_argument("--activity-id", required=True)
    p.add_argument("--operation", required=True, choices=sorted(CODE_OPERATIONS))
    p.add_argument("--state", default="running", choices=sorted(CODE_STATES))
    p.add_argument("--repo", default=""); p.add_argument("--repo-url", default="")
    p.add_argument("--branch", default=""); p.add_argument("--commit", default="")
    p.add_argument("--worktree-clean", choices=["yes", "no"])
    p.add_argument("--file", default=""); p.add_argument("--language", default="")
    p.add_argument("--symbol-type", default=""); p.add_argument("--symbol", default="")
    p.add_argument("--lines", default=""); p.add_argument("--message", default="")
    p.add_argument("--total-units", type=int); p.add_argument("--done-units", type=int)
    p.add_argument("--diff-added", type=int); p.add_argument("--diff-removed", type=int)
    p.add_argument("--patch-path", default=""); p.add_argument("--test-command", default="")
    p.add_argument("--exit-code", type=int); p.add_argument("--error-summary", default="")
    p.add_argument("--artifact-path", default="")
    p.add_argument("--snippet", default=""); p.add_argument("--snippet-file", default="")
    p.set_defaults(fn=cmd_code)
    p = sub.add_parser("wrap"); p.add_argument("--label", required=True)
    p.add_argument("--activity-id", default=""); p.add_argument("--repo", default="")
    p.add_argument("--branch", default=""); p.add_argument("--commit", default="")
    p.add_argument("--file", default=""); p.add_argument("--language", default="")
    p.add_argument("--symbol-type", default=""); p.add_argument("--symbol", default="")
    p.add_argument("--operation", default="", choices=[""] + sorted(CODE_OPERATIONS))
    p.add_argument("--total-units", type=int); p.add_argument("--artifact-path", default="")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p.set_defaults(fn=cmd_wrap)
    p = sub.add_parser("check"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("show"); p.set_defaults(fn=cmd_show)
    args = ap.parse_args(argv)
    if args.cmd == "wrap":
        if args.command and args.command[0] == "--":
            args.command = args.command[1:]
        if not args.command:
            ap.error("wrap needs a command after --")
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
