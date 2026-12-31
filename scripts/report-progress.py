#!/usr/bin/env python3
"""Report meaningful progress to the evergo cloud notify server.

The server owns DingTalk signing, rate limiting, dedupe and delivery.
This client only POSTs one event per meaningful new result to
https://ubuntuservice.site/evergo-agent/api/muse/progress with
Authorization: Bearer <EVERGO_MUSE_TOKEN>. The token is read ONLY from
the EVERGO_MUSE_TOKEN environment variable (secret manager / user env);
it is never written to source, docs, logs, queue files or the review
package. Without the env var events stay in the local persistent queue
and are reported as not safely configured -- never faked as sent.

Delivery rules:
- HTTP 200 + ok=true marks the event submitted; duplicate=true means the
  server already processed this event_id (no new id, no resend).
- Network errors / 5xx: keep in persistent queue, retry after
  2/5/10/30/60s backoff (next_retry_at persisted, survives restart).
- 401: stop retrying that event, report a config problem (token value
  is never printed). 400: record a safe error summary, do not retry.
- Sending never blocks the caller for long: short timeout, queue first.
- Screenshots: png/jpeg/webp/gif, decoded <= 5 MiB, sent once per
  event_id; the server returns screenshot_url and embeds it in DingTalk.
"""
import argparse, base64, hashlib, json, os, pathlib, re, sys, time
import urllib.error, urllib.request

ENDPOINT = "https://ubuntuservice.site/evergo-agent/api/muse/progress"
PROJECT = "Redmi-Note-11-5G-evergo-Ubuntu-22.04"
STATUSES = {"started", "progress", "review_ready", "completed",
            "blocked", "failed"}
BACKOFF = [2, 5, 10, 30, 60]
MAX_SCREENSHOT = 5 * 1024 * 1024
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp", ".gif": "image/gif"}
DEFAULT_QUEUE = os.environ.get(
    "EVERGO_NOTIFY_QUEUE",
    str(pathlib.Path.home() / ".cache" / "evergo-notify-queue.json"))

def redact(text):
    text = re.sub(r"(?i)bearer\s+\S+", "Bearer <redacted>", str(text))
    text = re.sub(r"(?i)(token|secret|password|api[_-]?key)\s*[:=]\s*\S+",
                  r"\1=<redacted>", text)
    text = re.sub(r"\b\d{15}\b", "<imei-redacted>", text)
    text = re.sub(r"\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b",
                  "<mac-redacted>", text)
    return text

def content_hash(payload):
    core = {k: payload.get(k) for k in
            ("task_id", "status", "title", "message", "result",
             "blocker", "next_step", "progress", "tests")}
    shot = payload.get("screenshot") or {}
    core["screenshot_sha256"] = (
        hashlib.sha256(base64.b64decode(shot["data_base64"])).hexdigest()
        if shot.get("data_base64") else "")
    return hashlib.sha256(
        json.dumps(core, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()[:16]

def make_event(task_id, status, title, version="1", **kw):
    if status not in STATUSES:
        raise ValueError(f"status must be one of {sorted(STATUSES)}")
    ev = {"project": PROJECT, "task_id": task_id, "status": status,
          "title": redact(title)}
    for k in ("progress", "message", "result", "tests", "blocker",
              "next_step"):
        if kw.get(k) not in (None, ""):
            ev[k] = redact(kw[k]) if isinstance(kw[k], str) else kw[k]
    if kw.get("screenshot"):
        ev["screenshot"] = kw["screenshot"]
    ev["event_id"] = kw.get("event_id") or (
        f"{task_id}-{status}-{version}-{content_hash(ev)}")
    return ev

def load_screenshot(path):
    p = pathlib.Path(path)
    mime = MIME.get(p.suffix.lower())
    if not mime:
        raise ValueError("截图只支持 png/jpeg/webp/gif")
    data = p.read_bytes()
    if not data:
        raise ValueError("截图为空文件，不提交空 Base64")
    if len(data) > MAX_SCREENSHOT:
        raise ValueError(
            f"截图 {len(data)} bytes 超过 5 MiB，请先缩小或转 JPEG/WebP")
    return {"mime_type": mime,
            "data_base64": base64.b64encode(data).decode()}

def load_queue(path):
    p = pathlib.Path(path)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []

def save_queue(path, queue):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(queue, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)  # atomic; token is never part of the queue

def post_event(ev, token, opener=None, timeout=10.0):
    """One delivery attempt. Returns (state, detail, screenshot_url).
    state: sent | duplicate | retry | auth_failed | bad_request"""
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(ev, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {token}"}, method="POST")
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=timeout) as resp:
            status = resp.status
            body = json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        status = e.code
        try:
            body = json.loads(e.read().decode() or "{}")
        except Exception:
            body = {}
    except Exception as e:  # network error: queue + backoff
        return "retry", f"网络错误（{type(e).__name__}）", ""
    if status == 200 and body.get("ok") is True:
        url = str(body.get("screenshot_url") or "")
        if body.get("duplicate") is True:
            return "duplicate", "服务器已处理该 event_id（duplicate）", url
        return "sent", "HTTP 200 ok=true", url
    if status == 401:
        return "auth_failed", "HTTP 401：令牌配置问题，停止重试", ""
    if status == 400:
        return "bad_request", redact(
            f"HTTP 400：{body.get('error') or body.get('message') or '请求无效'}"
        )[:300], ""
    if status >= 500:
        return "retry", f"HTTP {status}：服务器错误，退避重试", ""
    return "bad_request", f"HTTP {status}：未预期响应，不重试", ""

def enqueue(queue, ev, now=None):
    """Idempotent local enqueue: same event_id never queued twice."""
    now = time.time() if now is None else now
    for item in queue:
        if item["event"]["event_id"] == ev["event_id"]:
            return item, False
    item = {"event": ev, "state": "queued", "attempts": 0,
            "next_retry_at": now, "last_error": "", "screenshot_url": "",
            "created_at": now}
    queue.append(item)
    return item, True

def flush(queue, token, opener=None, now=None, force=False):
    """Attempt every due queued event once. Mutates queue in place;
    returns list of (event_id, state, detail)."""
    now = time.time() if now is None else now
    results = []
    if not token:
        return results  # unconfigured: stay queued, never fake-sent
    for item in queue:
        if item["state"] != "queued":
            continue
        if not force and item["next_retry_at"] > now:
            continue
        state, detail, url = post_event(item["event"], token, opener)
        item["attempts"] += 1
        item["last_error"] = "" if state in ("sent", "duplicate") else detail
        if url:
            item["screenshot_url"] = url
        if state in ("sent", "duplicate"):
            item["state"] = state
            # Drop screenshot bytes after delivery; keep the record small.
            shot = item["event"].pop("screenshot", None)
            if shot:
                item["event"]["screenshot_sent"] = shot["mime_type"]
        elif state == "retry":
            idx = min(item["attempts"] - 1, len(BACKOFF) - 1)
            item["next_retry_at"] = now + BACKOFF[idx]
        else:  # auth_failed / bad_request: terminal, no retry loop
            item["state"] = state
        results.append((item["event"]["event_id"], item["state"], detail))
    return results

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="向云端服务器上报进度事件（服务器负责钉钉发送）")
    ap.add_argument("--task", required=True)
    ap.add_argument("--status", required=True, choices=sorted(STATUSES))
    ap.add_argument("--title", required=True)
    ap.add_argument("--version", default="1",
                    help="内容版本，参与 event_id 幂等")
    ap.add_argument("--event-id", default="")
    ap.add_argument("--message", default="")
    ap.add_argument("--result", default="")
    ap.add_argument("--blocker", default="")
    ap.add_argument("--next-step", default="")
    ap.add_argument("--overall-percent", type=float)
    ap.add_argument("--current-percent", type=float)
    ap.add_argument("--current", default="")
    ap.add_argument("--tests-passed", type=int)
    ap.add_argument("--tests-failed", type=int)
    ap.add_argument("--tests-unverified", type=int)
    ap.add_argument("--screenshot", default="",
                    help="脱敏截图文件（png/jpeg/webp/gif，<=5MiB）")
    ap.add_argument("--queue", default=DEFAULT_QUEUE)
    ap.add_argument("--flush-only", action="store_true",
                    help="只补发队列中到期事件")
    a = ap.parse_args(argv)
    queue = load_queue(a.queue)
    if not a.flush_only:
        progress = None
        if a.overall_percent is not None or a.current:
            progress = {"overall_percent": a.overall_percent,
                        "current_percent": a.current_percent,
                        "current": redact(a.current)}
        tests = None
        if a.tests_passed is not None:
            tests = {"passed": a.tests_passed,
                     "failed": a.tests_failed or 0,
                     "unverified": a.tests_unverified or 0}
        try:
            shot = load_screenshot(a.screenshot) if a.screenshot else None
            ev = make_event(a.task, a.status, a.title, a.version,
                            event_id=a.event_id or None,
                            message=a.message, result=a.result,
                            blocker=a.blocker, next_step=a.next_step,
                            progress=progress, tests=tests, screenshot=shot)
        except ValueError as e:
            print(json.dumps({"ok": False, "reason": str(e)},
                             ensure_ascii=False))
            return 2
        item, added = enqueue(queue, ev)
        if not added and item["state"] in ("sent", "duplicate"):
            print(json.dumps({"ok": True, "event_id": ev["event_id"],
                              "state": item["state"],
                              "reason": "相同内容已提交，不重复发送"},
                             ensure_ascii=False))
            return 0
    token = os.environ.get("EVERGO_MUSE_TOKEN", "")
    results = flush(queue, token, force=a.flush_only)
    save_queue(a.queue, queue)
    pending = sum(1 for i in queue if i["state"] == "queued")
    out = {"ok": pending == 0, "configured": bool(token),
           "results": [{"event_id": e, "state": s, "detail": d}
                       for e, s, d in results],
           "pending": pending}
    if not token:
        out["reason"] = ("EVERGO_MUSE_TOKEN 未设置（未安全配置）：事件已入"
                         "本地持久队列，未发送，不得假称完成")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    sys.exit(main())
