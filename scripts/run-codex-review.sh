#!/usr/bin/env bash
# Codex independent re-verification: local safe checks only.
# Never accesses/modifies a real phone; no flash/erase/format/unlock.
set -u
cd "$(dirname "$0")/.." || exit 1
mkdir -p review/test-results
python3 - <<'PY'
import json, os, re, subprocess, sys, hashlib, pathlib
root = pathlib.Path.cwd()
checks = []
def check(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
build = (root/"scripts/build-ubuntu2204.sh").read_text(encoding="utf-8", errors="ignore")
check("target-22.04-jammy", 'UBUNTU_VERSION:-22.04' in build and 'CODENAME:-jammy' in build)
check("no-resolute-active", all("legacy" in l.lower() or "error" in l.lower()
      for l in build.splitlines() if "resolute" in l.lower() or "26.04" in l.lower()))
check("official-sources", "cdimage.ubuntu.com" in build and "ports.ubuntu.com" in build)
check("panel-explicit", 'PANEL="${PANEL:-}"' in build)
for cmd, name in [([sys.executable,"scripts/test-2204.py"],"test-2204"),
                  ([sys.executable,"scripts/test-hybrid-tools.py"],"test-hybrid-tools"),
                  ([sys.executable,"scripts/test-device.py"],"test-device"),
                  ([sys.executable,"scripts/test-progress.py"],"test-progress"),
                  ([sys.executable,"scripts/test-presence.py"],"test-presence"),
                  ([sys.executable,"scripts/test-progress-notify.py"],"test-progress-notify"),
                  ([sys.executable,"scripts/test-report-progress.py"],"test-report-progress"),
                  (["bash","scripts/run-selftests.sh"],"run-selftests"),
                  (["bash","-n","scripts/build-ubuntu2204.sh"],"bash-syntax-build"),
                  (["bash","-n","scripts/build-hybrid-boot.sh"],"bash-syntax-hybrid-boot"),
                  (["bash","-n","scripts/build-initramfs.sh"],"bash-syntax-initramfs"),
                  (["bash","-n","config/initramfs-init.sh"],"bash-syntax-init"),
                  (["bash","-n","config/hybrid-init.sh"],"bash-syntax-hybrid-init"),
                  (["bash","-n","config/gadget-setup.sh"],"bash-syntax-gadget")]:
    r = subprocess.run(cmd, capture_output=True, text=True)
    check(name, r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout+r.stderr).strip() else r.returncode)
# manifest verify (skip MANIFEST itself and result json)
bad = []
manifest = root/"MANIFEST.sha256"
if manifest.exists():
    for line in manifest.read_text(encoding="utf-8").splitlines():
        m = re.match(r"([0-9a-f]{64})\s+(\d+)\s+(.+)$", line)
        if not m: continue
        p = root/m.group(3)
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != m.group(1):
            bad.append(m.group(3))
check("ubuntu2604-archived", not any((root/p).exists() for p in [".github/workflows/build-ubuntu2604.yml","scripts/build-ubuntu2604.sh","scripts/test-2604.py"]))
check("manifest-complete", manifest.exists() and not bad, bad[:5])
# sensitive scan over deliverables/review (exclude this script's patterns)
hits = []
for p in list((root/"deliverables").rglob("*")) + list((root/"review").rglob("*")):
    if p.is_file() and p.suffix in {".md",".py",".sh",".csv",".json",".txt"}:
        t = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"(api[_-]?key|password|secret)\s*[:=]\s*(?!<|\$|\"\"|'')[A-Za-z0-9_\-]{8,}", t, re.I):
            hits.append(str(p.relative_to(root)))
check("no-sensitive-secrets", not hits, hits[:5])
artifact_status = (root/"artifacts/README.md").read_text(encoding="utf-8")
check("artifacts-honest-status", "Ubuntu 22.04" in artifact_status and "真机验收 0%" in artifact_status and "未刷写" in artifact_status)
result = {"ok": all(c["ok"] for c in checks), "checks": checks}
out = root/"review/test-results/codex-review-result.json"
out.write_text(json.dumps(result, ensure_ascii=False, indent=2))
print(json.dumps(result, ensure_ascii=False, indent=2))
sys.exit(0 if result["ok"] else 1)
PY
