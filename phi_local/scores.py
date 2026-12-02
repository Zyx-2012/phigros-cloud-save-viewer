"""B30 rules ported from Catrong/phi-plugin Save.getB19 (GPL-3.0).
P3 and B27 are independent lists; the same chart CAN contribute to both.
"""

import math

LEVELS = ("EZ", "HD", "IN", "AT")


def analyze(save: dict, constants: dict, metadata: dict | None = None) -> dict:
    metadata = metadata or {}
    records, warnings = [], []
    stats = {level: {"played": 0, "cleared": 0, "fc": 0, "phi": 0} for level in LEVELS}
    for song_id, levels in save.get("gameRecord", {}).items():
        for level, item in levels.items():
            if level not in LEVELS:
                warnings.append(f"未知难度：{song_id}/{level}")
                continue
            score, acc = item["score"], float(item["acc"])
            if not math.isfinite(acc) or not 0 <= acc <= 100 or not 0 <= score <= 1_000_000:
                raise ValueError("存档含无效分数或准确率")
            if score == 0 and acc == 0:
                continue
            values = constants.get(song_id, [])
            index = LEVELS.index(level)
            constant = float(values[index]) if index < len(values) and values[index] else None
            if constant is None:
                warnings.append(f"缺少定数：{song_id}/{level}，未参与 RKS 计算")
            rks = constant * ((acc - 55) / 45) ** 2 if constant and acc >= 70 else 0.0
            phi = score == 1_000_000
            fc = bool(item.get("fc")) or phi
            grade = (
                "φ"
                if phi
                else "FC"
                if fc
                else next(
                    (
                        g
                        for minimum, g in [
                            (960000, "V"),
                            (920000, "S"),
                            (880000, "A"),
                            (820000, "B"),
                            (700000, "C"),
                        ]
                        if score >= minimum
                    ),
                    "F",
                )
            )
            meta = metadata.get(song_id, {})
            records.append(
                {
                    "id": song_id,
                    "title": meta.get("title", song_id),
                    "composer": meta.get("composer", ""),
                    "level": level,
                    "difficulty": constant,
                    "score": score,
                    "acc": acc,
                    "fc": fc,
                    "grade": grade,
                    "rks": rks,
                }
            )
            stat = stats[level]
            stat["played"] += 1
            stat["cleared"] += score >= 700_000
            stat["fc"] += fc
            stat["phi"] += phi
    records.sort(key=lambda x: (-x["rks"], -x["score"], x["id"], x["level"]))
    known = [r for r in records if r["difficulty"] is not None]
    best = known[:27]
    phi = [r for r in known if r["score"] == 1_000_000][:3]
    rks = sum(r["rks"] for r in best + phi) / 30
    lookup = {(r["id"], r["level"]): r for r in records}
    suggestions = []
    for song_id, values in constants.items():
        for index, constant in enumerate(values):
            if not constant or index >= 4:
                continue
            current = lookup.get((song_id, LEVELS[index]))
            level = LEVELS[index]
            others = [r for r in known if (r["id"], r["level"]) != (song_id, level)]
            other_best = others[:27]
            other_phi = [r for r in others if r["score"] == 1_000_000][:3]
            b_sum = sum(r["rks"] for r in other_best)
            p_sum = sum(r["rks"] for r in other_phi)
            b_floor = other_best[-1]["rks"] if len(other_best) == 27 else 0
            p_floor = other_phi[-1]["rks"] if len(other_phi) == 3 else 0

            def gain(acc, ap=False, baseline=(constant, b_sum, b_floor, p_sum, p_floor)):
                difficulty, best_sum, best_floor, phi_sum, phi_floor = baseline
                candidate = float(difficulty) * ((acc - 55) / 45) ** 2 if acc >= 70 else 0
                # Re-select BOTH independent pools, including a new AP replacing a P slot.
                p_extra = max(0, candidate - phi_floor) if ap else 0
                return (best_sum + max(0, candidate - best_floor) + phi_sum + p_extra) / 30 - rks

            if current and current["score"] == 1_000_000:
                continue
            if gain(100, True) <= 1e-10:
                continue
            requires_ap = gain(100) < 0.01 - 1e-10
            if requires_ap:
                target_acc = 100.0
            else:
                low, high = max(70.0, current["acc"] if current else 0), 100.0
                for _ in range(36):
                    middle = (low + high) / 2
                    if gain(middle) >= 0.01 - 1e-10:
                        high = middle
                    else:
                        low = middle
                target_acc = min(100.0, math.ceil((high - 1e-9) * 100) / 100)
                requires_ap = target_acc == 100
            meta = metadata.get(song_id, {})
            suggestions.append(
                {
                    "id": song_id,
                    "title": meta.get("title", song_id),
                    "level": LEVELS[index],
                    "difficulty": constant,
                    "acc": current["acc"] if current else 0,
                    "target_acc": target_acc,
                    "requires_ap": requires_ap,
                    "played": current is not None,
                    "gain": gain(target_acc, requires_ap),
                }
            )
    suggestions.sort(key=lambda r: (not r["played"], r["target_acc"] - r["acc"], r["id"]))
    return {
        "version": 2,
        "rks": rks,
        "best": best,
        "phi": phi,
        "records": records,
        "stats": stats,
        "warnings": warnings,
        "suggestions": suggestions,
        "rule": "P3 + B27 / 30 (overlap allowed)",
    }
