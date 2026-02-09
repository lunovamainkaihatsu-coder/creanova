from dataclasses import dataclass, field
from typing import Dict
import uuid, time

CATEGORY_FIELDS = {
    "ゲーム企画": ["タイトル", "コンセプト", "メインメカニクス", "ターゲット"],
    "漫画アイデア": ["タイトル", "コンセプト", "主人公", "舞台"],
    "二次創作アイデア": ["タイトル", "原作", "切り口", "主要キャラ"],
}

@dataclass
class Project:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    category: str = "ゲーム企画"
    fields: Dict[str, str] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)

    @staticmethod
    def new(category: str):
        base = {k: "" for k in CATEGORY_FIELDS[category]}
        return Project(category=category, fields=base)
