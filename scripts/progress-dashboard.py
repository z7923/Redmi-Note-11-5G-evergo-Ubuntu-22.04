#!/usr/bin/env python3
"""Local, read-only live dashboard for the evergo Ubuntu 22.04 project."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ACTUAL_REPO_SLUG = "z7923/Redmi-Note-11-5G-evergo-Ubuntu-22.04"
ROM_NAME = "evergo_images_OS1.0.1.0.TGBCNXM_20240206.0000.00_13.0_cn_869f7220f4.tgz"
ROM_SIZE = 5_225_251_879
ROM_SHA256 = "FE52A0BEB196C97F4DB19E66FCDFCBA78FD8B09CAFCEE2ED6ACCA595C893D915"
DASHBOARD_VERSION = "1.0"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def human_size(value: int | None) -> str:
    if value is None:
        return "-"
    size = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return "-"


def short_time(value: str | None) -> str:
    if not value:
        return "-"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone().strftime(
            "%m-%d %H:%M:%S"
        )
    except ValueError:
        return value


class Runner:
    def __init__(self) -> None:
        self.flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    def run(
        self,
        command: list[str],
        timeout: float = 10,
        cwd: Path | None = None,
    ) -> tuple[int, str, str]:
        try:
            process = subprocess.run(
                command,
                cwd=str(cwd) if cwd else None,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=self.flags,
                check=False,
            )
            return process.returncode, process.stdout, process.stderr
        except (OSError, subprocess.TimeoutExpired) as exc:
            return 127, "", str(exc)


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address) -> None:
        error = sys.exc_info()[1]
        if isinstance(error, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


class DashboardState:
    def __init__(
        self,
        delivery_root: Path,
        git_root: Path,
        work_root: Path,
        adb_path: Path,
        repo_slug: str,
    ) -> None:
        self.delivery_root = delivery_root
        self.git_root = git_root
        self.work_root = work_root
        self.adb_path = adb_path
        self.repo_slug = repo_slug
        self.runner = Runner()
        self.lock = threading.RLock()
        self.cache: dict[str, tuple[float, object]] = {}
        self.cache_dir = delivery_root / "dashboard"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ci_cache_file = self.cache_dir / "ci-cache.json"

    def cached(self, name: str, ttl: float, producer):
        now = time.monotonic()
        with self.lock:
            entry = self.cache.get(name)
            if entry and now - entry[0] < ttl:
                return entry[1]
        value = producer()
        with self.lock:
            self.cache[name] = (time.monotonic(), value)
        return value

    def git_state(self) -> dict:
        def produce() -> dict:
            if not (self.git_root / ".git").exists():
                return {
                    "available": False,
                    "path": str(self.git_root),
                    "branch": "-",
                    "head": "-",
                    "subject": "no local repository",
                    "dirty": 0,
                }
            rc1, branch, _ = self.runner.run(
                ["git", "-C", str(self.git_root), "branch", "--show-current"], 5
            )
            rc2, head, _ = self.runner.run(
                ["git", "-C", str(self.git_root), "rev-parse", "--short=10", "HEAD"], 5
            )
            rc3, subject, _ = self.runner.run(
                ["git", "-C", str(self.git_root), "log", "-1", "--format=%s%n%cI"], 5
            )
            rc4, status, _ = self.runner.run(
                ["git", "-C", str(self.git_root), "status", "--porcelain"], 5
            )
            parts = subject.strip().splitlines() if rc3 == 0 else []
            return {
                "available": True,
                "path": str(self.git_root),
                "branch": branch.strip() if rc1 == 0 else "-",
                "head": head.strip() if rc2 == 0 else "-",
                "subject": parts[0] if parts else "-",
                "commit_time": parts[1] if len(parts) > 1 else "",
                "dirty": len([line for line in status.splitlines() if line.strip()]) if rc4 == 0 else None,
            }

        return self.cached("git", 5, produce)

    def device_state(self) -> dict:
        def produce() -> dict:
            if not self.adb_path.exists():
                return {
                    "online": False,
                    "state": "ADB 工具不存在",
                    "model": "-",
                    "device": "-",
                    "version": "-",
                    "slot": "-",
                    "unlocked": None,
                    "verified_boot": "-",
                    "selinux": "-",
                }
            rc, out, _ = self.runner.run([str(self.adb_path), "devices", "-l"], 6)
            if rc != 0:
                return {
                    "online": False,
                    "state": "ADB 服务不可用",
                    "model": "-",
                    "device": "-",
                    "version": "-",
                    "slot": "-",
                    "unlocked": None,
                    "verified_boot": "-",
                    "selinux": "-",
                }
            serial = None
            detail = ""
            for line in out.splitlines()[1:]:
                if not line.strip():
                    continue
                fields = line.split()
                if len(fields) >= 2:
                    serial = fields[0]
                    detail = line
                    break
            if not serial:
                return {
                    "online": False,
                    "state": "未连接设备",
                    "model": "-",
                    "device": "-",
                    "version": "-",
                    "slot": "-",
                    "unlocked": None,
                    "verified_boot": "-",
                    "selinux": "-",
                }
            model_match = re.search(r"model:(\S+)", detail)
            device_match = re.search(r"device:(\S+)", detail)
            if " unauthorized " in f" {detail} ":
                state = "未授权"
            elif " offline " in f" {detail} ":
                state = "离线"
            elif " device " in f" {detail} ":
                state = "在线"
            else:
                state = "状态未知"

            props = {}
            if state == "在线":
                shell_cmd = (
                    "getprop ro.product.device; getprop ro.mi.os.version.name; "
                    "getprop ro.build.version.incremental; getprop ro.boot.slot_suffix; "
                    "getprop ro.boot.flash.locked; getprop ro.boot.verifiedbootstate; "
                    "getenforce"
                )
                rc_props, prop_out, _ = self.runner.run(
                    [str(self.adb_path), "-s", serial, "shell", shell_cmd], 7
                )
                if rc_props == 0:
                    values = [line.strip() for line in prop_out.splitlines()]
                    keys = [
                        "device",
                        "mi_os",
                        "incremental",
                        "slot",
                        "flash_locked",
                        "verified_boot",
                        "selinux",
                    ]
                    props = dict(zip(keys, values))
            locked = props.get("flash_locked")
            return {
                "online": state == "在线",
                "state": state,
                "model": model_match.group(1) if model_match else "-",
                "device": props.get("device") or (device_match.group(1) if device_match else "-"),
                "version": props.get("incremental") or props.get("mi_os") or "-",
                "slot": props.get("slot") or "-",
                "unlocked": locked == "0" if locked in {"0", "1"} else None,
                "verified_boot": props.get("verified_boot") or "-",
                "selinux": props.get("selinux") or "-",
            }

        return self.cached("device", 4, produce)

    def gh_api(self, endpoint: str) -> dict | list | None:
        rc, out, _ = self.runner.run(
            ["gh", "api", f"repos/{self.repo_slug}/{endpoint}"], 12
        )
        if rc != 0 or not out.strip():
            return None
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            return None

    def ci_state(self) -> dict:
        def produce() -> dict:
            workflow_specs = (
                ("build-ubuntu2204", "build-ubuntu2204.yml"),
                ("ci-offline", "ci-offline.yml"),
            )
            candidates_by_workflow: dict[str, list[dict]] = {}
            for wanted, workflow_file in workflow_specs:
                payload = self.gh_api(f"actions/workflows/{workflow_file}/runs?per_page=1")
                candidates_by_workflow[wanted] = (
                    payload.get("workflow_runs", [])
                    if isinstance(payload, dict)
                    else []
                )
            if not any(candidates_by_workflow.values()):
                cached = self._load_ci_cache()
                if cached:
                    cached["from_cache"] = True
                    return cached
                return {"available": False, "from_cache": False, "workflows": []}

            workflows = []
            for wanted, _workflow_file in workflow_specs:
                candidates = candidates_by_workflow.get(wanted, [])
                if not candidates:
                    workflows.append(
                        {
                            "name": wanted,
                            "available": False,
                            "status": "unknown",
                            "conclusion": "",
                            "progress": 0,
                            "steps_completed": 0,
                            "steps_total": 0,
                            "current_step": "尚无记录",
                            "jobs": [],
                        }
                    )
                    continue
                run = candidates[0]
                jobs_payload = self.gh_api(
                    f"actions/runs/{run['id']}/jobs?per_page=100"
                )
                jobs = jobs_payload.get("jobs", []) if isinstance(jobs_payload, dict) else []
                steps_total = 0
                steps_completed = 0
                current_steps = []
                job_rows = []
                for job in jobs:
                    steps = job.get("steps", [])
                    steps_total += len(steps)
                    completed = sum(1 for step in steps if step.get("status") == "completed")
                    steps_completed += completed
                    running = [
                        step.get("name")
                        for step in steps
                        if step.get("status") == "in_progress"
                    ]
                    current_steps.extend(running)
                    job_rows.append(
                        {
                            "name": job.get("name", "job"),
                            "status": job.get("status", "unknown"),
                            "conclusion": job.get("conclusion") or "",
                            "steps_completed": completed,
                            "steps_total": len(steps),
                            "current_step": running[0] if running else "",
                            "steps": [
                                {
                                    "name": step.get("name", ""),
                                    "status": step.get("status", "unknown"),
                                    "conclusion": step.get("conclusion") or "",
                                }
                                for step in steps
                            ],
                        }
                    )

                status = run.get("status", "unknown")
                conclusion = run.get("conclusion") or ""
                if status == "completed" and conclusion == "success":
                    progress = 100
                elif steps_total:
                    progress = round(steps_completed / steps_total * 100, 1)
                else:
                    progress = 0
                current_step = (
                    ", ".join(current_steps)
                    if current_steps
                    else ("等待 runner" if status == "queued" else ("完成" if status == "completed" else "执行中"))
                )
                workflows.append(
                    {
                        "name": wanted,
                        "available": True,
                        "id": run.get("id"),
                        "status": status,
                        "conclusion": conclusion,
                        "head_sha": (run.get("head_sha") or "")[:10],
                        "created_at": run.get("created_at"),
                        "updated_at": run.get("updated_at"),
                        "url": run.get("html_url", ""),
                        "progress": progress,
                        "steps_completed": steps_completed,
                        "steps_total": steps_total,
                        "current_step": current_step,
                        "jobs": job_rows,
                    }
                )
            result = {
                "available": True,
                "from_cache": False,
                "updated_at": utc_now(),
                "workflows": workflows,
            }
            self._write_ci_cache(result)
            return result

        return self.cached("ci", 5, produce)

    def _load_ci_cache(self) -> dict | None:
        try:
            return json.loads(self.ci_cache_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def _write_ci_cache(self, state: dict) -> None:
        temporary = self.ci_cache_file.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(self.ci_cache_file)
        except OSError:
            pass

    def artifact_state(self) -> dict:
        def produce() -> dict:
            items = []
            rom_path = Path(r"D:\BaiduNetdiskDownload") / ROM_NAME
            if rom_path.exists():
                size = rom_path.stat().st_size
                items.append(
                    {
                        "name": "官方线刷包",
                        "path": str(rom_path),
                        "size": size,
                        "size_text": human_size(size),
                        "status": "完整" if size == ROM_SIZE else "大小不符",
                        "sha256": ROM_SHA256,
                    }
                )

            extracted = self.delivery_root / "rom-analysis" / "extracted"
            for name, title in (
                ("vendor_a.img", "vendor_a"),
                ("product_a.img", "product_a"),
                ("system_ext_a.img", "system_ext_a"),
                ("mi_ext_a.img", "mi_ext_a"),
            ):
                path = extracted / name
                if path.exists():
                    size = path.stat().st_size
                    items.append(
                        {
                            "name": title,
                            "path": str(path),
                            "size": size,
                            "size_text": human_size(size),
                            "status": "已导出",
                            "sha256": "",
                        }
                    )

            rootfs_paths = []
            for pattern in (
                "actions-artifacts-*/*/*/rootfs-ubuntu2204-desktop-*.tar.gz",
                "actions-artifacts-*/*/*/*/rootfs-ubuntu2204-desktop-*.tar.gz",
            ):
                rootfs_paths.extend(self.work_root.glob(pattern))
            for path in sorted(set(rootfs_paths)):
                size = path.stat().st_size
                items.append(
                    {
                        "name": path.name,
                        "path": str(path),
                        "size": size,
                        "size_text": human_size(size),
                        "status": "已构建",
                        "sha256": "",
                    }
                )

            for report_name, title in (
                ("OS1.0.1.0-BOOT-ANALYSIS.md", "OEM boot/DTB 分析"),
                ("OS1.0.1.0-VENDOR-ANALYSIS.md", "vendor/HAL/基带分析"),
                ("BOOT-USERDATA-IMPLEMENTATION.md", "boot/userdata 实现记录"),
                ("vendor-hal-summary.json", "VINTF/HAL 矩阵"),
            ):
                path = self.delivery_root / "rom-analysis" / report_name
                if path.exists():
                    size = path.stat().st_size
                    items.append(
                        {
                            "name": title,
                            "path": str(path),
                            "size": size,
                            "size_text": human_size(size),
                            "status": "已生成",
                            "sha256": "",
                        }
                    )
            return {"items": items, "generated_at": utc_now()}

        return self.cached("artifacts", 10, produce)

    def files_state(self) -> dict:
        def produce() -> dict:
            rom = self.delivery_root / "rom-analysis"
            work = self.work_root
            rootfs_patterns = [
                "actions-artifacts-*/*/*/rootfs-ubuntu2204-desktop-*.tar.gz",
                "actions-artifacts-*/*/*/*/rootfs-ubuntu2204-desktop-*.tar.gz",
            ]
            rootfs = []
            for pattern in rootfs_patterns:
                rootfs.extend(work.glob(pattern))
            names = {p.name for p in rootfs}
            def has_glob(*patterns: str) -> bool:
                for base in (
                    self.delivery_root,
                    self.delivery_root / "artifacts",
                    self.delivery_root / "rom-analysis",
                    self.work_root,
                ):
                    for pattern in patterns:
                        if any(base.glob(pattern)):
                            return True
                return False

            return {
                "rom_verified": (Path(r"D:\BaiduNetdiskDownload") / ROM_NAME).exists(),
                "boot_report": (rom / "OS1.0.1.0-BOOT-ANALYSIS.md").exists(),
                "vendor_report": (rom / "OS1.0.1.0-VENDOR-ANALYSIS.md").exists(),
                "implementation_report": (rom / "BOOT-USERDATA-IMPLEMENTATION.md").exists(),
                "hal_summary": (rom / "vendor-hal-summary.json").exists(),
                "vendor_image": (rom / "extracted" / "vendor_a.img").exists(),
                "rootfs_tianma": any("tianma" in name for name in names) or has_glob(
                    "ubuntu2204-tianma-*.zip"
                ),
                "rootfs_csot": any("csot" in name for name in names),
                "boot_packer": (self.git_root / "scripts" / "mkbootimg_v2.py").exists(),
                "ext4_builder": (self.git_root / "scripts" / "build-ubuntu2204.sh").exists(),
                "initramfs_builder": (self.git_root / "scripts" / "build-initramfs.sh").exists(),
                "hybrid_ramdisk_builder": (self.git_root / "scripts" / "build-hybrid-ramdisk.py").exists(),
                "release_boot": has_glob(
                    "boot-ubuntu2204-*-unsigned.img",
                    "**/boot-ubuntu2204-desktop-*-unsigned.img",
                    "actions-artifacts-*/*/*/boot-ubuntu2204-*-unsigned.img",
                    "actions-artifacts-*/*/*/*/boot-ubuntu2204-*-unsigned.img",
                ),
                "release_userdata": has_glob(
                    "userdata-ubuntu2204-*.simg",
                    "**/userdata-ubuntu2204-*.simg",
                    "actions-artifacts-*/*/*/userdata-ubuntu2204-*.simg",
                    "actions-artifacts-*/*/*/*/userdata-ubuntu2204-*.simg",
                ),
                "recovery_verified": False,
                "avb_verified": False,
                "halium_integrated": False,
                "backup_verified": False,
            }

        return self.cached("files", 6, produce)

    def build_phases(self, files: dict, ci: dict, git: dict) -> dict:
        workflows = {item["name"]: item for item in ci.get("workflows", [])}
        offline = workflows.get("ci-offline", {})
        offline_ok = (
            offline.get("status") == "completed"
            and offline.get("conclusion") == "success"
            and offline.get("head_sha") == git.get("head", "")[:10]
        )
        real_build = files.get("release_userdata", False)

        phases = [
            {
                "name": "原机与官方 ROM 证据",
                "units": [
                    ("真机只读采集", files.get("boot_report") or files.get("vendor_report")),
                    ("官方 ROM 完整校验", files.get("rom_verified")),
                    ("boot / vendor / 基带离线分析", files.get("boot_report") and files.get("vendor_report")),
                ],
            },
            {
                "name": "Ubuntu 22.04 桌面 rootfs",
                "units": [
                    ("Tianma rootfs", files.get("rootfs_tianma")),
                    ("CSOT rootfs", files.get("rootfs_csot")),
                ],
            },
            {
                "name": "userdata / initramfs 构建链",
                "units": [
                    ("boot v2 打包器与官方逐字节回归", files.get("boot_packer") and files.get("implementation_report")),
                    ("保守 ext4 userdata 生成代码", files.get("ext4_builder") and files.get("implementation_report")),
                    ("完整 OEM ramdisk 混合注入器", files.get("hybrid_ramdisk_builder")),
                    ("离线 CI 全部通过", offline_ok),
                    ("ARM64 真实 userdata / initramfs 产物", real_build),
                ],
            },
            {
                "name": "AVB、回滚与恢复",
                "units": [
                    ("官方 AVB 结构分析", files.get("implementation_report")),
                    ("原厂 boot 反向打包验证", files.get("boot_report") and files.get("implementation_report")),
                    ("unsigned 候选 boot 实构建", files.get("release_boot")),
                    ("AVB / bootloader 启动策略验证", files.get("avb_verified")),
                    ("完整备份与恢复流程验证", files.get("backup_verified")),
                ],
            },
            {
                "name": "Halium / 原厂 HAL / 基带",
                "units": [
                    ("super 动态分区提取", files.get("vendor_image")),
                    ("80 个唯一 HAL 清单", files.get("hal_summary")),
                    ("md1img 基带容器确认", files.get("vendor_report")),
                    ("super/vendor 动态挂载实现", files.get("halium_integrated")),
                    ("RILD / CCCI / NVRAM 启动", files.get("halium_integrated")),
                    ("显示 / 相机 / 音频 HAL 真机验证", False),
                ],
            },
            {
                "name": "真机验收",
                "units": [
                    ("屏幕与亮度", False),
                    ("触摸与指纹", False),
                    ("GPU 与桌面合成", False),
                    ("Wi‑Fi / 蓝牙", False),
                    ("音频 / 麦克风 / 扬声器", False),
                    ("传感器 / 振动", False),
                    ("睡眠 / 唤醒 / 充电", False),
                    ("电话 / 短信 / 移动数据", False),
                    ("VoLTE / 5G / IMS", False),
                    ("相机", False),
                ],
            },
        ]

        rows = []
        total_done = 0
        total_units = 0
        for phase in phases:
            units = phase["units"]
            done = sum(1 for _name, complete in units if complete)
            total = len(units)
            percent = round(done / total * 100, 1) if total else None
            rows.append(
                {
                    "name": phase["name"],
                    "done": done,
                    "total": total,
                    "percent": percent,
                    "units": [
                        {"name": name, "done": bool(complete)} for name, complete in units
                    ],
                }
            )
            total_done += done
            total_units += total

        acceptance = rows[-1]
        return {
            "phases": rows,
            "executed_units": total_done,
            "total_units": total_units,
            "execution_percent": round(total_done / total_units * 100, 1) if total_units else 0,
            "acceptance_percent": (
                round(acceptance["done"] / acceptance["total"] * 100, 1)
                if acceptance["total"]
                else 0
            ),
            "formula": "每个阶段按明确列出的工作单元计数；没有按时间猜测百分比",
        }

    def thread_state(self, name: str) -> dict:
        path = self.delivery_root / "dashboard" / f"{name}-thread.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data["available"] = True
                data["source"] = str(path)
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {
            "available": False,
            "name": {"android": "安卓真机线程", "muse": "Muse 云端线程", "dsh": "DSH 当前会话"}.get(
                name, name
            ),
            "status": "unknown",
            "label": "状态文件不可用",
            "task": "-",
            "current": "-",
            "items": [],
            "next": [],
            "blockers": ["未找到状态文件"],
            "updated_at": None,
        }

    def blockers(self, files: dict, device: dict) -> list[dict]:
        blockers = []
        if not files.get("release_boot") or not files.get("release_userdata"):
            blockers.append(
                {
                    "severity": "高",
                    "title": "尚无经过校验的可刷镜像组",
                    "detail": "rootfs 已有，但真实 ARM64 userdata/initramfs 产物和候选 boot 尚需构建并审查。",
                }
            )
        if not files.get("avb_verified"):
            blockers.append(
                {
                    "severity": "高",
                    "title": "AVB 与解锁状态启动策略未验证",
                    "detail": "官方 boot 内嵌 vbmeta 为 RSA4096 签名，公开工具不能伪造小米私钥。",
                }
            )
        if not files.get("backup_verified"):
            blockers.append(
                {
                    "severity": "高",
                    "title": "敏感分区备份/恢复尚未验收",
                    "detail": "nvdata/nvram/persist、IMEI、射频校准与完整恢复流程必须先验证。",
                }
            )
        blockers.append(
            {
                "severity": "高",
                "title": "OEM 4.14 内核缺少现代命名空间能力",
                "detail": "USER_NS 与 MOUNT_NS 未启用，Snap/Flatpak/systemd 部分沙箱能力会受限。",
            }
        )
        blockers.append(
            {
                "severity": "中",
                "title": "面板仍是 UNKNOWN",
                "detail": "XINLI 不能可靠映射 Tianma/CSOT；lcm_info 对普通 ADB shell 拒绝读取。",
            }
        )
        if not files.get("halium_integrated"):
            blockers.append(
                {
                    "severity": "高",
                    "title": "Halium/基带/相机兼容尚未集成",
                    "detail": "原厂 RILD、CCCI、NVRAM、Camera 与图形 HAL 尚未在 Ubuntu 用户态跑通。",
                }
            )
        if not device.get("online"):
            blockers.append(
                {
                    "severity": "中",
                    "title": "ADB 设备当前不在线",
                    "detail": "连接设备后页面会自动刷新手机状态。",
                }
            )
        return blockers

    def get_state(self) -> dict:
        git = self.git_state()
        device = self.device_state()
        ci = self.ci_state()
        artifacts = self.artifact_state()
        files = self.files_state()
        progress = self.build_phases(files, ci, git)
        return {
            "dashboard_version": DASHBOARD_VERSION,
            "generated_at": utc_now(),
            "computer_status": "在线",
            "repo": self.repo_slug,
            "git": git,
            "device": device,
            "ci": ci,
            "progress": progress,
            "threads": {
                "android": self.thread_state("android"),
                "muse": self.thread_state("muse"),
                "dsh": self.thread_state("dsh"),
            },
            "artifacts": artifacts,
            "blockers": self.blockers(files, device),
            "sources": {
                "delivery_root": str(self.delivery_root),
                "git_root": str(self.git_root),
                "adb": str(self.adb_path),
            },
        }


HTML_PLACEHOLDER = "__DASHBOARD_HTML__"


def make_handler(state: DashboardState, html_path: Path):
    html = html_path.read_text(encoding="utf-8") if html_path.exists() else "missing dashboard html"

    class Handler(BaseHTTPRequestHandler):
        server_version = "EvergoProgress/1.0"

        def log_message(self, fmt, *args):
            return

        def send_body(self, code: int, content_type: str, body: bytes):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self.send_body(200, "text/html; charset=utf-8", html.encode("utf-8"))
                return
            if parsed.path == "/api/state":
                body = json.dumps(state.get_state(), ensure_ascii=False).encode("utf-8")
                self.send_body(200, "application/json; charset=utf-8", body)
                return
            if parsed.path == "/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                try:
                    while True:
                        payload = json.dumps(state.get_state(), ensure_ascii=False)
                        self.wfile.write(f"event: state\ndata: {payload}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        time.sleep(2)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return
            self.send_body(404, "text/plain; charset=utf-8", b"not found")

    return Handler


def main() -> None:
    workspace_default = Path(
        r"E:\codex\2026-12-27\new-chat\work\evergo-repo-stage-20261227\evergo-delivery"
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument(
        "--delivery-root",
        type=Path,
        default=Path(os.environ.get("EVERGO_DELIVERY_ROOT", r"D:\Redmi-Note-11-5G-evergo-Ubuntu-22.04")),
    )
    parser.add_argument(
        "--git-root",
        type=Path,
        default=Path(os.environ.get("EVERGO_GIT_ROOT", str(workspace_default))),
    )
    parser.add_argument(
        "--work-root",
        type=Path,
        default=Path(
            os.environ.get(
                "EVERGO_WORK_ROOT", r"E:\codex\2026-12-27\new-chat\work"
            )
        ),
    )
    parser.add_argument(
        "--adb",
        type=Path,
        default=Path(
            os.environ.get(
                "EVERGO_ADB",
                r"E:\codex\2026-12-27\new-chat\work\platform-tools\adb.exe",
            )
        ),
    )
    parser.add_argument("--repo", default=ACTUAL_REPO_SLUG)
    args = parser.parse_args()

    html_path = Path(__file__).resolve().parent / "dashboard" / "index.html"
    if not html_path.exists():
        html_path = Path(__file__).resolve().parent.parent / "dashboard" / "index.html"
    state = DashboardState(
        delivery_root=args.delivery_root,
        git_root=args.git_root,
        work_root=args.work_root,
        adb_path=args.adb,
        repo_slug=args.repo,
    )
    server = QuietThreadingHTTPServer((args.host, args.port), make_handler(state, html_path))
    print(f"Evergo progress dashboard: http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
