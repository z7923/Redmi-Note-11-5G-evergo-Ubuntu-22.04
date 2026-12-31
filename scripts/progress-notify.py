#!/usr/bin/env python3
"""10-minute fallback progress reports for Redmi-Note-11-5G-evergo-Ubuntu-22.04.

Primary channel is immediate server reporting (report-progress.py):
every meaningful new result is POSTed at once and the cloud server
owns DingTalk signing/rate-limit/dedupe/delivery. This scheduler is
only the no-new-content fallback; it never sends to DingTalk directly.

Rules implemented:
- Start notice immediately; then every 10 minutes while a TASK is
  actually running, based on last_progress_sent_at (single timer).
- Completion/failure/blocked/authorization notices are immediate and
  stop the periodic cycle. No active task -> no periodic messages.
- Per-task next_progress_due_at / last_progress_sent_at /
  scheduler_generation persisted in a state file (not memory only),
  idempotency key task_id+cycle+status prevents duplicate sends
  across restarts/workers. Throttled well below 20/min.
- Every message title contains [Redmi-Note-11-5G-evergo-Ubuntu-22.04 · Muse] and
  always has 最新结果 and 截图 sections. Screenshots embed only via
  HTTPS URLs reachable by DingTalk; without authorized hosting the
  message states the screenshot is saved in the review package and
  cannot be embedded. Local paths/file://data URI are never used
  as image URLs. Delivery goes through report-progress.py to the
  cloud server (token only from EVERGO_MUSE_TOKEN env); nothing
  secret is written to state/logs.
"""
import argparse, json, os, pathlib, sys, time

INTERVAL = 600  # 10 minutes
ACTIVE = {"running", "in_progress", "进行中"}

def load_state(path):
    p = pathlib.Path(path)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"tasks": {}, "sent_keys": []}

def save_state(path, state):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2))
    tmp.replace(p)  # atomic

def screenshot_section(shot):
    if not shot:
        return "截图：当前没有可展示截图"
    if shot.get("url", "").startswith("https://") and shot.get("redacted"):
        reuse = "（沿用最近截图）" if shot.get("reused") else ""
        return (f"截图{reuse}：![{shot.get('id','screenshot')}]"
                f"({shot['url']})\n截图时间：{shot.get('time','')}，"
                f"主题：{shot.get('theme','')}")
    return (f"截图无法嵌入钉钉，已保存在审查包：{shot.get('file','')} "
            f"（{shot.get('time','')}，主题 {shot.get('theme','')}）；"
            "缺少钉钉可访问的 HTTPS 托管，未假称已发送图片")

def format_progress(snap, latest_result, shot, heartbeat=False):
    lines = [
        "[Redmi-Note-11-5G-evergo-Ubuntu-22.04 · Muse]",
        f"任务：{snap['task_id']} {snap.get('summary','')}（{snap.get('state','')}）",
        f"阶段/子任务/步骤：{snap.get('phase','')} / {snap.get('subtask','')} / {snap.get('step','')}",
        f"代码：{snap.get('repo','')} {snap.get('file_path','')} "
        f"{snap.get('symbol','')} {snap.get('lines','')} {snap.get('operation','')}",
        f"进度：步骤 {snap.get('step_progress','')}，阶段执行 {snap.get('stage_execution','')}，"
        f"任务执行 {snap.get('task_execution','')}，整体执行 {snap.get('project_execution','')}",
        f"验收进度：{snap.get('acceptance','')}，待审查 {snap.get('waiting_review',0)} 项",
        f"最新结果：{latest_result or '暂无新结果'}",
    ]
    if heartbeat:
        lines.append("本周期暂无新结果（心跳）；已完成步骤与当前停留操作见上，百分比未虚增")
    lines += [
        f"产物/测试：{snap.get('artifact','NONE')}；通过 {snap.get('tests_passed',0)}、"
        f"失败 {snap.get('tests_failed',0)}、未验证 {snap.get('tests_unverified',0)}",
        f"blocker：{snap.get('blocker') or '无'}；下一步：{snap.get('next_step','')}",
        f"状态更新时间：{snap.get('updated_at','')}",
        screenshot_section(shot),
        "提醒：Muse 自测不代表 Codex 已审查通过",
    ]
    return "\n".join(lines)

def due_messages(state, snap, now, latest_result="", shot=None):
    """Return list of (idempotency_key, message) to send at time now."""
    task = snap["task_id"]
    entry = state["tasks"].setdefault(task, {
        "generation": 1, "last_progress_sent_at": None,
        "next_progress_due_at": None, "stopped": False})
    out = []
    status = snap.get("state", "")
    def emit(kind, msg):
        cycle = int(now // INTERVAL)
        key = f"{task}+{kind}+{cycle}+g{entry['generation']}"
        if key in state["sent_keys"]:
            return
        state["sent_keys"].append(key)
        out.append((key, msg))
    if status in ACTIVE and not entry["stopped"]:
        if entry["last_progress_sent_at"] is None:
            emit("started", format_progress(snap, latest_result or "任务已开始", shot))
            entry["last_progress_sent_at"] = now
            entry["next_progress_due_at"] = now + INTERVAL
        elif now >= (entry["next_progress_due_at"] or 0):
            emit("progress", format_progress(
                snap, latest_result, shot, heartbeat=not latest_result))
            entry["last_progress_sent_at"] = now
            entry["next_progress_due_at"] = now + INTERVAL
    elif status in {"done", "failed", "blocked", "waiting_review",
                    "已完成", "失败", "阻塞", "待审查"}:
        if not entry["stopped"]:
            emit(f"final-{status}", format_progress(snap, latest_result, shot))
            entry["stopped"] = True
            entry["next_progress_due_at"] = None
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(description="10 分钟真实进度通知调度")
    ap.add_argument("--state", default="logs/progress-notify-state.json")
    ap.add_argument("--snapshot", required=True, help="进度快照 JSON 文件")
    ap.add_argument("--latest-result", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", action="store_true",
                    help="把到期消息作为 progress 事件上报云端服务器（兜底）")
    a = ap.parse_args(argv)
    snap = json.loads(pathlib.Path(a.snapshot).read_text(encoding="utf-8"))
    state = load_state(a.state)
    msgs = due_messages(state, snap, time.time(), a.latest_result,
                        snap.get("screenshot"))
    save_state(a.state, state)
    for key, msg in msgs:
        print(f"[{key}]\n{msg}\n---")
        if a.report and not a.dry_run:
            # Fallback only: enqueue one server event per due cycle.
            # Immediate meaningful events use report-progress.py directly.
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "rp", pathlib.Path(__file__).with_name("report-progress.py"))
            rp = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(rp)
            ev = rp.make_event(snap["task_id"], "progress",
                               "10 分钟兜底进度（无新内容时心跳）",
                               version=key, message=msg[:1500])
            queue = rp.load_queue(rp.DEFAULT_QUEUE)
            rp.enqueue(queue, ev)
            rp.flush(queue, os.environ.get("EVERGO_MUSE_TOKEN", ""))
            rp.save_queue(rp.DEFAULT_QUEUE, queue)
    if not msgs:
        print("本周期无到期通知（无活动任务或未到 10 分钟）")
    return 0

if __name__ == "__main__":
    sys.exit(main())
