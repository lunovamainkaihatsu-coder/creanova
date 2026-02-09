import json, os
from typing import List
from .models import Project

DB_DIR = "data"
DB_PATH = os.path.join(DB_DIR, "projects.json")

def _ensure_db():
    os.makedirs(DB_DIR, exist_ok=True)
    if not os.path.exists(DB_PATH):
        with open(DB_PATH, "w", encoding="utf-8") as f:
            json.dump({"projects": []}, f, ensure_ascii=False, indent=2)

def load_projects() -> List[Project]:
    _ensure_db()
    with open(DB_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [Project(**p) for p in raw.get("projects", [])]

def save_projects(projects: List[Project]):
    _ensure_db()
    payload = {"projects": [p.__dict__ for p in projects]}
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
