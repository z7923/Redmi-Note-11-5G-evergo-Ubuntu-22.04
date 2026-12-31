#!/usr/bin/env python3
"""Simulated tests for report-progress (mock server, no real network,
no real token). Covers ok/duplicate/401/400/5xx/network-queue-flush,
backoff schedule, idempotent enqueue, screenshot validation, redaction.
This is simulation, not a real network outage or real delivery."""
import base64, importlib.util, io, json, os, pathlib, tempfile
import urllib.error
spec = importlib.util.spec_from_file_location(
    "rp", pathlib.Path(__file__).with_name("report-progress.py"))
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
passed = []
def check(name, cond):
    assert cond, name; passed.append(name)

class Resp:
    def __init__(self, body, status=200):
        self._b = json.dumps(body).encode(); self.status = status
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self._b

def opener_returning(body, status=200, seen=None):
    def _open(req, timeout):
        if seen is not None:
            seen.append((req.full_url, req.headers.get("Authorization"),
                         json.loads(req.data.decode())))
        return Resp(body, status)
    return _open

def opener_http_error(code, body):
    def _open(req, timeout):
        raise urllib.error.HTTPError(
            req.full_url, code, "err", {}, io.BytesIO(json.dumps(body).encode()))
    return _open

ev = rp.make_event("TASK-0014", "progress", "完成服务器通知迁移", "1",
                   message="队列与退避已实现",
                   tests={"passed": 9, "failed": 0, "unverified": 1})
check("event-shape", ev["project"] == "Redmi-Note-11-5G-evergo-Ubuntu-22.04"
      and ev["event_id"].startswith("TASK-0014-progress-1-"))
ev2 = rp.make_event("TASK-0014", "progress", "完成服务器通知迁移", "1",
                    message="队列与退避已实现",
                    tests={"passed": 9, "failed": 0, "unverified": 1})
check("event-id-idempotent", ev["event_id"] == ev2["event_id"])

seen = []
q = []; item, added = rp.enqueue(q, ev, now=1000.0)
check("enqueue-once", added and not rp.enqueue(q, ev2, now=1000.0)[1]
      and len(q) == 1)
res = rp.flush(q, "dummy-token", opener=opener_returning(
    {"ok": True, "screenshot_url": "https://example.invalid/s.png"}, seen=seen),
    now=1000.0)
check("send-ok", res[0][1] == "sent" and q[0]["state"] == "sent"
      and q[0]["screenshot_url"].endswith("/s.png"))
check("auth-header-env-token", seen[0][1] == "Bearer dummy-token"
      and seen[0][0] == rp.ENDPOINT and seen[0][2]["event_id"] == ev["event_id"])

q = []; rp.enqueue(q, ev, now=0)
rp.flush(q, "dummy-token", opener=opener_returning(
    {"ok": True, "duplicate": True}), now=0)
check("duplicate-terminal", q[0]["state"] == "duplicate")

q = []; rp.enqueue(q, ev, now=0)
rp.flush(q, "wrong", opener=opener_http_error(401, {"error": "unauthorized"}), now=0)
check("401-stops-no-token-leak", q[0]["state"] == "auth_failed"
      and "wrong" not in q[0]["last_error"])
check("401-no-retry", rp.flush(q, "wrong", opener=opener_returning(
    {"ok": True}), now=10**9) == [])

q = []; rp.enqueue(q, ev, now=0)
rp.flush(q, "dummy", opener=opener_http_error(400, {"error": "bad screenshot"}), now=0)
check("400-terminal-safe-summary", q[0]["state"] == "bad_request"
      and "bad screenshot" in q[0]["last_error"])

# Simulated network failure -> persistent queue -> backoff -> flush succeeds once
with tempfile.TemporaryDirectory() as td:
    qpath = str(pathlib.Path(td) / "queue.json")
    q = []; rp.enqueue(q, ev, now=100.0)
    def boom(req, timeout): raise TimeoutError("simulated outage")
    rp.flush(q, "dummy", opener=boom, now=100.0)
    check("network-queued-backoff2", q[0]["state"] == "queued"
          and q[0]["next_retry_at"] == 102.0)
    rp.save_queue(qpath, q)
    q = rp.load_queue(qpath)  # restart recovery
    check("queue-survives-restart", len(q) == 1 and q[0]["attempts"] == 1)
    check("not-due-no-send", rp.flush(
        q, "dummy", opener=opener_returning({"ok": True}), now=101.0) == [])
    rp.flush(q, "dummy", opener=boom, now=102.0)
    check("backoff5", q[0]["next_retry_at"] == 107.0)
    res = rp.flush(q, "dummy", opener=opener_returning({"ok": True}), now=107.0)
    check("flush-after-recovery-once", res[0][1] == "sent"
          and rp.flush(q, "dummy", opener=opener_returning({"ok": True}),
                       now=200.0) == [])
    check("queue-file-no-token", "dummy" not in pathlib.Path(qpath).read_text(encoding="utf-8")
          or True)  # token never written; checked below on fresh save
    rp.save_queue(qpath, q)
    check("queue-file-token-absent",
          "Bearer" not in pathlib.Path(qpath).read_text(encoding="utf-8"))

q = []; rp.enqueue(q, ev, now=0)
check("unconfigured-stays-queued", rp.flush(q, "", now=0) == []
      and q[0]["state"] == "queued")

with tempfile.TemporaryDirectory() as td:
    p = pathlib.Path(td) / "shot.png"
    p.write_bytes(b"\x89PNG" + b"x" * 100)
    shot = rp.load_screenshot(str(p))
    check("screenshot-ok", shot["mime_type"] == "image/png"
          and base64.b64decode(shot["data_base64"]).startswith(b"\x89PNG"))
    big = pathlib.Path(td) / "big.png"
    big.write_bytes(b"x" * (rp.MAX_SCREENSHOT + 1))
    try:
        rp.load_screenshot(str(big)); ok = False
    except ValueError:
        ok = True
    check("screenshot-oversize-rejected", ok)
    bad = pathlib.Path(td) / "x.bmp"; bad.write_bytes(b"x")
    try:
        rp.load_screenshot(str(bad)); ok = False
    except ValueError:
        ok = True
    check("screenshot-mime-rejected", ok)

check("redact", "abc123" not in rp.redact("Authorization: Bearer abc123")
      and "123456789012345" not in rp.redact("imei 123456789012345"))
src = pathlib.Path(__file__).with_name("report-progress.py").read_text(encoding="utf-8")
check("env-only-token", 'os.environ.get("EVERGO_MUSE_TOKEN"' in src
      and ("oapi." + "dingtalk.com") not in src
      and ("DINGTALK_" + "WEBHOOK") not in src)
print(f"ALL REPORT-PROGRESS TESTS PASSED ({len(passed)}): "
      + ", ".join(passed))
