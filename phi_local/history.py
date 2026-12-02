"""Bounded local observation history. Stored inside the existing encrypted state."""

import hashlib
import json

LIMIT = 100


def append_snapshot(history, report, timestamp, source):
    records = [
        {key: r[key] for key in ("id", "title", "level", "score", "acc", "rks", "fc")}
        for r in report["records"]
    ]
    fingerprint = hashlib.sha256(json.dumps(records, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    history = list(history or [])
    if history and history[-1]["fingerprint"] == fingerprint and history[-1]["source"] == source:
        return history
    history.append(
        {
            "at": timestamp,
            "source": source,
            "rks": report["rks"],
            "fingerprint": fingerprint,
            "records": records,
            "stats": report["stats"],
        }
    )
    return history[-LIMIT:]


def public_history(history):
    history = history or []
    snapshots = [{key: snapshot[key] for key in ("at", "source", "rks", "stats")} for snapshot in history]
    changes = []
    if len(history) > 1 and history[-1]["source"] == history[-2]["source"]:
        before = {(r["id"], r["level"]): r for r in history[-2]["records"]}
        after = {(r["id"], r["level"]): r for r in history[-1]["records"]}
        for key in sorted(before.keys() | after.keys()):
            a, b = before.get(key), after.get(key)
            if a != b:
                changes.append({"id": key[0], "level": key[1], "before": a, "after": b})
    return {
        "snapshots": snapshots,
        "changes": changes,
        "limit": LIMIT,
        "note": "仅记录本机观察到的存档；没有绑定前历史。离线导入不保证来自同一玩家；来源切换不计算差异。",
    }
