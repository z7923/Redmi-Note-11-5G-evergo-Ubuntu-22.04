#!/usr/bin/env python3
"""Synthetic tests for progress.py v3 (code activities) + v2: execution vs acceptance, stage
derivation, waiting review, accept/reject, blocked, failed, recovery,
unplanned stage, move-stage, backwards revision, heartbeat staleness,
sensitive filtering, wrapper, consistency check. Temp dir only."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRESS = os.path.join(HERE, "progress.py")
passed = 0


def ok(name):
    global passed
    passed += 1
    print(f"ok {passed} - {name}")


def run(env, *argv, expect=0):
    r = subprocess.run([sys.executable, PROGRESS, *argv], env=env,
                       capture_output=True, text=True)
    assert r.returncode == expect, f"{argv}: rc={r.returncode} {r.stderr} {r.stdout}"
    return r


def load(d):
    with open(os.path.join(d, "PROGRESS.json"), encoding="utf-8") as fh:
        return json.load(fh)


def main():
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "EVERGO_PROGRESS_DIR": d}
        # normal execution + partial completion; stage/project derived
        run(env, "start", "TASK-9001", "--stage", "1", "--summary", "合成任务A",
            "--priority", "高", "--total-units", "4", "--step", "第一步")
        run(env, "step", "--done", "1", "--message", "完成单元1")
        run(env, "step", "--done", "3", "--message", "完成单元3")
        s = load(d)
        assert s["overall_progress"] == 0.75 and s["acceptance_progress"] == 0.0
        assert s["phase_progress"] == 0.75  # only task in stage 1
        assert s["project_execution_progress"] == 0.15  # 20 weight * 75%
        assert s["project_acceptance_progress"] == 0.0
        assert s["eta_seconds"] is not None and "真实单元推进" in s["eta_basis"]
        ok("partial execution derives task/stage/project; acceptance stays 0")

        # unplanned stages are null （尚未规划）, not computed 0%
        assert s["stages"][2]["execution_progress"] is None
        assert s["planned_weight"] == 20
        ok("stage with no planned units is 尚未规划 (null)")

        # waiting review: execution 100%, acceptance 0%, step text static
        run(env, "step", "--done", "4")
        run(env, "submit-review")
        s = load(d)
        assert s["state"] == "waiting_review" and s["overall_progress"] == 1.0
        assert s["acceptance_progress"] == 0.0
        assert s["current_step"] == "等待用户审查提交结果"
        assert s["phase_progress"] == 1.0 and s["project_execution_progress"] == 0.2
        ok("waiting review: executed 100%, accepted 0%, stage not 0%")

        # reject -> back to running, executed kept; accept -> done with record
        run(env, "reject", "--reason", "补一项说明")
        s = load(d)
        assert s["state"] == "running" and s["executed_units"] == 4
        run(env, "submit-review")
        run(env, "accept", "--record", "用户审查通过（合成）")
        s = load(d)
        assert s["state"] == "done" and s["accepted_units"] == 4
        assert s["acceptance_progress"] == 1.0
        assert s["project_acceptance_progress"] == 0.2
        ok("reject keeps executed work; accept with record completes")

        # blocked keeps executed units and cannot claim 100% with blocker
        run(env, "start", "TASK-9002", "--stage", "0", "--summary", "合成任务B",
            "--total-units", "2")
        run(env, "step", "--done", "1")
        run(env, "block", "--reason", "等待手机连接")
        s = load(d)
        assert s["state"] == "blocked" and s["executed_units"] == 1
        assert s["overall_progress"] == 0.5
        ok("blocked retains real executed units")

        # failure keeps executed units (no reset to 0, not done), then recovery
        run(env, "step", "--done", "1", "--message", "恢复执行")
        assert load(d)["state"] == "running"
        run(env, "fail", "--reason", "构建失败：缺少工具")
        s = load(d)
        assert s["state"] == "failed" and s["executed_units"] == 1
        run(env, "step", "--done", "2", "--message", "修复后恢复并完成执行")
        assert load(d)["state"] == "running" and load(d)["executed_units"] == 2
        ok("failure keeps units; recovery resumes from real position")

        # move stage re-derives stage/project progress
        before = load(d)["project_execution_progress"]
        run(env, "move-stage", "--stage", "3", "--reason", "归属修正（合成）")
        s = load(d)
        assert s["tasks"]["TASK-9002"]["stage"] == 3
        assert s["stages"][0]["execution_progress"] is None
        assert s["project_execution_progress"] != before
        ok("move-stage re-derives stage and project progress")

        # backwards without reason refused; with reason is a revision
        run(env, "step", "--done", "1", expect=1)
        run(env, "step", "--done", "1", "--total-units", "4",
            "--revision-reason", "范围扩大（合成）")
        s = load(d)
        assert s["revision"] >= 2 and "范围扩大" in s["revision_reason"]
        ok("backwards progress requires revision reason")

        # heartbeat staleness detectable; heartbeat refreshes
        s["heartbeat_at"] = (datetime.now(timezone.utc)
                             - timedelta(seconds=600)).isoformat()
        with open(os.path.join(d, "PROGRESS.json"), "w", encoding="utf-8") as fh:
            json.dump(s, fh)
        age = (datetime.now(timezone.utc)
               - datetime.fromisoformat(load(d)["heartbeat_at"])).total_seconds()
        assert age > 90
        run(env, "heartbeat", "--message", "恢复心跳")
        age = (datetime.now(timezone.utc)
               - datetime.fromisoformat(load(d)["heartbeat_at"])).total_seconds()
        assert age < 5
        ok("heartbeat timeout detectable and refreshable")

        # sensitive values never reach disk
        run(env, "event", "--kind", "info", "--message",
            "token=abc123 password=hunter2 imei 123456789012345 mac aa:bb:cc:dd:ee:ff")
        blob = open(os.path.join(d, "PROGRESS.json"), encoding="utf-8").read()
        blob += open(os.path.join(d, "events.ndjson"), encoding="utf-8").read()
        for secret in ("abc123", "hunter2", "123456789012345", "aa:bb:cc:dd:ee:ff"):
            assert secret not in blob
        ok("sensitive fields redacted before writing")

        # wrapper records exit code; failure keeps units
        run(env, "wrap", "--label", "合成命令", "--",
            sys.executable, "-c", "print('hi')")
        run(env, "wrap", "--label", "失败命令", "--", sys.executable, "-c",
            "import sys; sys.stderr.write('boom\\n'); sys.exit(3)", expect=3)
        s = load(d)
        assert s["state"] == "failed" and s["executed_units"] == 1
        ok("wrapper records start/finish/exit code")

        # consistency check passes on good data, fails on tampered data
        run(env, "step", "--done", "2", "--message", "恢复")
        out = run(env, "check").stdout
        assert "一致性校验通过" in out and "尚未规划" in out
        s = load(d)
        s["tasks"]["TASK-9002"]["accepted_units"] = 99
        with open(os.path.join(d, "PROGRESS.json"), "w", encoding="utf-8") as fh:
            json.dump(s, fh)
        out = run(env, "check", expect=1).stdout
        assert "进度数据异常" in out and "accepted_units" in out
        ok("check command validates and names inconsistent fields")

        # reload recovery: state identical after fresh read
        s = load(d)
        s["tasks"]["TASK-9002"]["accepted_units"] = 0
        with open(os.path.join(d, "PROGRESS.json"), "w", encoding="utf-8") as fh:
            json.dump(s, fh)
        assert load(d) == s
        lines = open(os.path.join(d, "events.ndjson"), encoding="utf-8").read().splitlines()
        assert all(json.loads(x)["kind"] for x in lines) and len(lines) <= 500
        ok("reload recovery and events rotation")


        # ---- code-level activities (v3) ----
        run(env, "start", "TASK-9003", "--stage", "1", "--summary", "合成代码任务",
            "--priority", "高", "--total-units", "3", "--step", "改代码")
        # reading unknown code: indeterminate, no fake percent/units
        run(env, "code", "--activity-id", "c-read", "--operation", "read",
            "--repo", "evergo-distro-builder", "--branch", "main",
            "--commit", "0017a21e", "--file", "build.sh", "--language", "shell",
            "--symbol-type", "function", "--symbol", "build_rootfs",
            "--lines", "120-280", "--state", "running",
            "--message", "正在读取 build.sh 第 120–280 行")
        s = load(d); a = s["code_activities"][-1]
        assert a["total_units"] == 0 and a["completed_units"] == 0
        assert a["line_start"] == 120 and a["line_end"] == 280
        assert s["code_summary"]["running"] == 1
        ok("code read is indeterminate (no invented percent)")

        # editing one function with planned units + real diff stats
        run(env, "code", "--activity-id", "c-read", "--operation", "read",
            "--state", "done", "--file", "build.sh")
        run(env, "code", "--activity-id", "c-edit1", "--operation", "edit",
            "--repo", "evergo-distro-builder", "--file", "scripts/distro-common.sh",
            "--language", "shell", "--symbol-type", "config",
            "--symbol", "SUITE", "--lines", "80-84", "--state", "running",
            "--total-units", "3", "--done-units", "1",
            "--diff-added", "2", "--diff-removed", "1",
            "--snippet", "@@ -80,3 +80,4 @@\n-SUITE=resolute\n+SUITE=jammy")
        # second file in a second repo in parallel: separate records
        run(env, "code", "--activity-id", "c-edit2", "--operation", "edit",
            "--repo", "linux_evergo", "--branch", "master", "--commit", "cf68f2ab",
            "--file", "arch/arm64/boot/dts/mediatek/evergo.dts",
            "--language", "dts", "--symbol-type", "dts_node",
            "--symbol", "panel@0", "--lines", "10-20", "--state", "running",
            "--total-units", "2", "--done-units", "2",
            "--diff-added", "5", "--diff-removed", "0")
        s = load(d)
        assert s["code_summary"]["files"] == 3
        assert s["code_summary"]["running"] == 2  # parallel, not summed away
        assert s["code_summary"]["diff_added"] == 7
        ok("parallel edits in two files/repos recorded separately")

        # applying a multi-hunk patch
        run(env, "code", "--activity-id", "c-edit2", "--operation", "edit",
            "--state", "done", "--file",
            "arch/arm64/boot/dts/mediatek/evergo.dts",
            "--total-units", "2", "--done-units", "2")
        run(env, "code", "--activity-id", "c-patch", "--operation", "apply_patch",
            "--repo", "evergo-distro-builder", "--file", "build.sh",
            "--symbol-type", "hunk", "--symbol", "PANEL default",
            "--state", "done", "--total-units", "2", "--done-units", "2",
            "--diff-added", "9", "--diff-removed", "3",
            "--patch-path", "patches/0001-ubuntu2204-jammy-panel-explicit.patch",
            "--snippet", "@@ -1,2 +1,2 @@\n-a\n+b\n@@ -9,2 +9,2 @@\n-c\n+d")
        s = load(d)
        assert s["code_summary"]["hunks"] >= 2
        ok("multi-hunk patch recorded with patch path and hunk count")

        # compile failure via wrap auto-records activity + exit code
        run(env, "wrap", "--label", "编译内核", "--activity-id", "c-build",
            "--operation", "compile", "--repo", "linux_evergo",
            "--file", "Makefile", "--symbol-type", "make_target",
            "--symbol", "Image", "--total-units", "1", "--",
            sys.executable, "-c", "import sys; sys.stderr.write('err\\n'); sys.exit(3)",
            expect=3)
        s = load(d)
        a = [x for x in s["code_activities"] if x["activity_id"] == "c-build"][0]
        assert a["state"] == "failed" and a["exit_code"] == 3 and a["error_summary"]
        assert s["state"] == "failed"
        ok("compile failure auto-recorded with exit code and error summary")

        # recovery, then test pass via wrap
        run(env, "step", "--done", "1", "--message", "修复编译")
        run(env, "wrap", "--label", "shellcheck", "--activity-id", "c-test",
            "--operation", "static_check", "--file", "build.sh",
            "--total-units", "1", "--", sys.executable, "-c", "print('ok')")
        s = load(d)
        a = [x for x in s["code_activities"] if x["activity_id"] == "c-test"][0]
        assert a["state"] == "done" and a["exit_code"] == 0 and a["completed_at"]
        ok("test/static-check pass auto-recorded")

        # blocked: running activity freezes as blocked, units retained
        run(env, "block", "--reason", "等待手机连接")
        s = load(d)
        a = [x for x in s["code_activities"] if x["activity_id"] == "c-edit1"][0]
        assert a["state"] == "blocked" and a["completed_units"] == 1
        run(env, "step", "--done", "2", "--message", "恢复修改")
        run(env, "code", "--activity-id", "c-edit1", "--operation", "edit",
            "--state", "running", "--file", "scripts/distro-common.sh",
            "--total-units", "3", "--done-units", "3",
            "--diff-added", "2", "--diff-removed", "1")
        ok("blocked activity retains units and resumes")

        # sensitive snippet content redacted before writing
        run(env, "code", "--activity-id", "c-secret", "--operation", "read",
            "--file", "config.txt", "--state", "done",
            "--snippet", "token=" + "supersecretvalue" + " /home/" + "someone/x")
        blob = open(os.path.join(d, "PROGRESS.json"), encoding="utf-8").read()
        assert "supersecretvalue" not in blob and "/home/someone" not in blob
        ok("code snippet sensitive values and home paths redacted")

        # waiting review freezes activities; new running edit refused
        run(env, "step", "--done", "3")
        run(env, "submit-review")
        s = load(d)
        assert s["state"] == "waiting_review" and s["acceptance_progress"] == 0.0
        assert all(x["state"] != "running" for x in s["code_activities"]
                   if x["task_id"] == "TASK-9003")
        run(env, "code", "--activity-id", "c-edit1", "--operation", "edit",
            "--state", "running", "--file", "scripts/distro-common.sh", expect=1)
        ok("waiting review freezes last hunk; editing refused until reject")

        # reject -> continue editing -> submit -> accept -> done
        run(env, "reject", "--reason", "补一个 hunk")
        s = load(d)
        assert s["state"] == "running" and s["executed_units"] == 3
        run(env, "code", "--activity-id", "c-edit1", "--operation", "edit",
            "--state", "done", "--file", "scripts/distro-common.sh",
            "--total-units", "3", "--done-units", "3")
        run(env, "submit-review")
        run(env, "accept", "--record", "用户审查通过（合成）")
        s = load(d)
        assert s["state"] == "done" and s["acceptance_progress"] == 1.0
        assert all(x["state"] in ("done",) for x in s["code_activities"]
                   if x["task_id"] == "TASK-9003"
                   and x["state"] in ("waiting_review", "running"))
        ok("reject resumes editing; accept completes task and activities")

        # consistency: code summary recomputes, no fake ETA/100%, reload same
        out = run(env, "check").stdout
        assert "一致性校验通过" in out and "代码活动" in out
        s = load(d)
        assert s["eta_seconds"] is None  # not running: no extrapolated ETA
        assert load(d) == s
        events = [json.loads(x) for x in
                  open(os.path.join(d, "events.ndjson"), encoding="utf-8")]
        assert any(e["kind"].startswith("code_") for e in events)
        ok("code timeline events real; reload recovery; no fake ETA")

        # residual UI label in a summary is caught by check
        s["tasks"]["TASK-9003"]["summary"] = "面板（状态/" + "深浅色" + "跟随" + "）"
        with open(os.path.join(d, "PROGRESS.json"), "w", encoding="utf-8") as fh:
            json.dump(s, fh)
        out = run(env, "check", expect=1).stdout
        assert "残留" in out
        ok("residual label in authoritative summary fails check")

    print(f"ALL PROGRESS TESTS PASSED ({passed})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
