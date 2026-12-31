#!/usr/bin/env python3
"""Accelerated-clock simulation: 30-minute task, dedupe, stop rules."""
import importlib.util, pathlib
spec = importlib.util.spec_from_file_location(
    "pn", pathlib.Path(__file__).with_name("progress-notify.py"))
pn = importlib.util.module_from_spec(spec); spec.loader.exec_module(pn)
passed = []
def check(name, cond):
    assert cond, name; passed.append(name)

snap = {"task_id": "TASK-0011", "summary": "模拟长任务", "state": "running",
        "phase": "阶段1", "subtask": "构建", "step": "编译",
        "repo": "Redmi-Note-11-5G-evergo-Ubuntu-22.04", "file_path": "scripts/build-ubuntu2604.sh",
        "symbol": "main", "lines": "L1-60", "operation": "compile",
        "step_progress": "1/3", "stage_execution": "94%",
        "task_execution": "50%", "project_execution": "20%",
        "acceptance": "0%", "waiting_review": 7, "artifact": "NONE",
        "tests_passed": 8, "tests_failed": 0, "tests_unverified": 6,
        "blocker": "", "next_step": "继续", "updated_at": "2026-12-27T02:40:00+08:00"}
state = {"tasks": {}, "sent_keys": []}
t0 = 1_700_000_000
m0 = pn.due_messages(state, snap, t0, "已开始")
check("t0-started", len(m0) == 1 and "Redmi-Note-11-5G-evergo-Ubuntu-22.04 · Muse" in m0[0][1])
check("t5-none", pn.due_messages(state, snap, t0 + 300) == [])
m10 = pn.due_messages(state, snap, t0 + 600, "")
check("t10-heartbeat", len(m10) == 1 and "本周期暂无新结果" in m10[0][1]
      and "暂无新结果" in m10[0][1])
m20 = pn.due_messages(state, snap, t0 + 1200, "新产物 X")
check("t20-result", len(m20) == 1 and "最新结果：新产物 X" in m20[0][1])
# duplicate worker / restart at same cycle: no resend
check("dedupe", pn.due_messages(state, snap, t0 + 1200, "新产物 X") == [])
check("screenshot-missing-explicit", "当前没有可展示截图" in m20[0][1])
shot = {"id": "s1", "file": "review/screenshots/a.png",
        "time": "2026-12-27 02:40", "theme": "light", "redacted": True}
m30 = pn.due_messages(state, snap, t0 + 1800, "结果 Y", shot)
check("screenshot-no-https-explicit",
      "截图无法嵌入钉钉，已保存在审查包" in m30[0][1]
      and "file://" not in m30[0][1])
done = dict(snap, state="waiting_review")
mf = pn.due_messages(state, done, t0 + 1900, "已提交待审查")
check("final-immediate", len(mf) == 1)
check("stopped-after-final",
      pn.due_messages(state, done, t0 + 3600) == []
      and pn.due_messages(state, snap, t0 + 3600) == [])
idle = {"tasks": {}, "sent_keys": []}
check("no-task-no-send",
      pn.due_messages(idle, dict(snap, task_id="TASK-9999",
                                 state="pending"), t0) == [])
https_shot = {"id": "s2", "url": "https://example.invalid/s.png",
              "time": "2026-12-27 02:41", "theme": "dark",
              "redacted": True, "reused": True}
sec = pn.screenshot_section(https_shot)
check("https-embed-reuse-labelled", "![s2](https://" in sec and "沿用最近截图" in sec)
print(f"ALL PROGRESS-NOTIFY TESTS PASSED ({len(passed)}): " + ", ".join(passed))
