#!/usr/bin/env python3
import importlib.util, pathlib
spec = importlib.util.spec_from_file_location(
    "presence", pathlib.Path(__file__).with_name("presence.py"))
pr = importlib.util.module_from_spec(spec); spec.loader.exec_module(pr)
passed = []
def check(name, cond):
    assert cond, name; passed.append(name)
now = 1_700_000_000
check("never-unknown", pr.evaluate(None, now)["computer_status"] == "未知")
check("fresh-online", pr.evaluate(now - 30, now)["computer_status"] == "在线")
check("threshold-edge", pr.evaluate(now - 120, now)["computer_status"] == "在线")
check("stale-offline", pr.evaluate(now - 121, now)["computer_status"] == "离线")
check("clock-skew-future-not-online-forever",
      pr.evaluate(now - 3600, now)["computer_status"] == "离线")
lines = pr.status_lines(pr.evaluate(now - 10, now), device_status="未连接",
                        pending_sync=3, d_writable=True, last_sync="2026-12-27")
check("online-device-unconnected",
      "电脑状态：在线" in lines and "设备状态：未连接" in lines)
lines = pr.status_lines(pr.evaluate(now - 9999, now), pending_sync=5)
check("offline-lines", any("D 盘同步：暂停" in l for l in lines)
      and any("USB 通道已离线" in l for l in lines))
lines = pr.status_lines(pr.evaluate(None, now), pending_sync=101)
check("unknown-lines", "电脑状态：未知" in lines
      and any("等待同步" in l for l in lines))
print(f"ALL PRESENCE TESTS PASSED ({len(passed)}): " + ", ".join(passed))
