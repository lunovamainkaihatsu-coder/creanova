from .models import Project

RPG_PHASES = [
    (0.00, "村（はじまり）"),
    (0.11, "森（発見）"),
    (0.31, "火山（情熱と試練）"),
    (0.51, "氷の台地（整理と構築）"),
    (0.71, "王都（完成目前）"),
    (0.91, "魔王城前（仕上げ）"),
    (1.01, "光の王国（完成！）"),
]

def calc_progress(p: Project) -> float:
    total = len(p.fields)
    if total == 0:
        return 0.0
    filled = sum(1 for v in p.fields.values() if (v or "").strip())
    return round(filled / total, 3)

def rpg_stage(progress: float) -> str:
    for threshold, name in RPG_PHASES:
        if progress < threshold:
            return name
    return RPG_PHASES[-1][1]
