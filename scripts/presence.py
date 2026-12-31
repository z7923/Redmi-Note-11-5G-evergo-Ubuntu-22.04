#!/usr/bin/env python3
"""Computer presence heartbeat evaluation (Redmi-Note-11-5G-evergo-Ubuntu-22.04).

The local bridge sends a heartbeat every 30s to the cloud endpoint
(server action reportPresence). Cloud side decides status:
- last heartbeat within 120s  -> 在线
- older than 120s             -> 离线 (+最后在线时间)
- never received              -> 未知 (never guess)
Computer status only describes the local bridge/D-drive/USB host;
it is never derived from browser state, cloud execution, or phone
connection. Heartbeats carry no serials or secrets. Offline notices
are sent by the cloud watchdog, not the (offline) local machine.
"""
import json, sys, time

THRESHOLD = 120  # seconds; heartbeat every 30s

def evaluate(last_heartbeat_at, now=None):
    now = time.time() if now is None else now
    if not last_heartbeat_at:
        return {"computer_status": "未知", "last_heartbeat_at": None,
                "last_online_at": None}
    age = now - last_heartbeat_at
    if age <= THRESHOLD:
        return {"computer_status": "在线",
                "last_heartbeat_at": last_heartbeat_at,
                "last_online_at": last_heartbeat_at}
    return {"computer_status": "离线",
            "last_heartbeat_at": last_heartbeat_at,
            "last_online_at": last_heartbeat_at}

def status_lines(presence, device_status="未知", pending_sync=0,
                 d_writable=None, last_sync=None, cloud_task="已完成"):
    st = presence["computer_status"]
    lines = [f"电脑状态：{st}", f"设备状态：{device_status}"]
    if st == "在线":
        lines += [f"最后心跳：{presence['last_heartbeat_at']}",
                  f"D 盘状态：{'可写' if d_writable else '不可写'}",
                  f"最近同步：{last_sync or '从未'}",
                  f"待同步文件：{pending_sync}"]
    elif st == "离线":
        lines += [f"最后在线：{presence['last_online_at']}",
                  "D 盘同步：暂停，等待电脑重新上线",
                  f"待同步内容：{pending_sync} 项",
                  f"云端任务：{cloud_task}",
                  "设备采集：不可用，USB 通道已离线"]
    else:
        lines += ["最后心跳：从未收到（本地 bridge 未上报）",
                  f"待同步内容：{pending_sync} 项（云端完成，等待同步）"]
    return lines

if __name__ == "__main__":
    last = float(sys.argv[1]) if len(sys.argv) > 1 else None
    print(json.dumps(evaluate(last), ensure_ascii=False))
