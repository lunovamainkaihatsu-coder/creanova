import json
import os
import random
import uuid
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, List, Optional

import streamlit as st


# =========================================================
# 追加：AIイラスト添削モジュール（存在しない/壊れてても落ちないように）
# =========================================================
IMPORT_OK = False
IMPORT_ERROR = ""

try:
    from modules.critique_ai.app import page_illustration_critique, page_critique_gallery

    IMPORT_OK = True
except Exception as _e:
    IMPORT_ERROR = str(_e)

    def page_illustration_critique() -> None:
        st.title("🎨 AIイラスト添削")
        st.warning("添削モジュールが実行できない/読み込みに失敗しました。")
        st.code(
            "想定パス：creanova/modules/critique_ai/app.py\n"
            "想定関数：page_illustration_critique(), page_critique_gallery()",
            language="text",
        )
        st.error(f"読み込みエラー詳細：{IMPORT_ERROR}")

    def page_critique_gallery() -> None:
        st.title("🖼 添削ギャラリー")
        st.warning("添削モジュールが実行できない/読み込みに失敗しました。")
        st.code(
            "想定パス：creanova/modules/critique_ai/app.py\n"
            "想定関数：page_illustration_critique(), page_critique_gallery()",
            language="text",
        )
        st.error(f"読み込みエラー詳細：{IMPORT_ERROR}")


# =========================================================
# 基本設定
# =========================================================
DATA_FILE = "creanova_data.json"

ASSETS_DIR = Path("assets")
USER_ASSETS_DIR = Path("user_assets")
# =========================================================
# テンプレ（初期：イラストだけ）
# - ここから projects[].sections を自動生成する
# =========================================================
TEMPLATES: Dict[str, Any] = {
    "illustration_basic": {
        "label": "イラスト：基本（構図→キャラ→資料）",
        "kind": "イラスト",
        "sections": [
            {
                "title": "構図",
                "fields": [
                    {"key": "concept", "label": "イメージ/狙い", "type": "textarea"},
                    {"key": "memo", "label": "メモ", "type": "textarea"},
                ],
            },
            {
                "title": "キャラクター",
                "children": [
                    {
                        "title": "ルナ",
                        "fields": [
                            {"key": "appearance", "label": "見た目/服装", "type": "textarea"},
                            {"key": "personality", "label": "性格/雰囲気", "type": "textarea"},
                            {"key": "refs", "label": "参考（リンク/メモ）", "type": "textarea"},
                        ],
                    },
                    {
                        "title": "おれ",
                        "fields": [
                            {"key": "appearance", "label": "見た目/服装", "type": "textarea"},
                            {"key": "personality", "label": "性格/雰囲気", "type": "textarea"},
                            {"key": "refs", "label": "参考（リンク/メモ）", "type": "textarea"},
                        ],
                    },
                ],
            },
            {
                "title": "参考資料",
                "fields": [
                    {"key": "links", "label": "リンク集/メモ", "type": "textarea"},
                    {"key": "folder", "label": "保存場所（パス/URL）", "type": "text"},
                ],
            },
            {
                "title": "作業ログ",
                "fields": [
                    {"key": "today", "label": "今日やったこと", "type": "textarea"},
                    {"key": "next", "label": "次やること", "type": "textarea"},
                ],
            },
        ],
    },
}


def _new_id(prefix: str = "sec") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def list_templates_for_kind(kind: str) -> List[str]:
    keys = [k for k, v in TEMPLATES.items() if v.get("kind") == kind]
    return keys

def find_section_by_id(sections: List[Dict[str, Any]], sid: str) -> Optional[Dict[str, Any]]:
    for sec in sections:
        if sec.get("id") == sid:
            return sec
        ch = sec.get("children", []) or []
        hit = find_section_by_id(ch, sid)
        if hit:
            return hit
    return None

def delete_section_by_id(sections: List[Dict[str, Any]], sid: str) -> bool:
    # 直下で見つかれば削除
    for i, sec in enumerate(list(sections)):
        if sec.get("id") == sid:
            sections.pop(i)
            return True
        # 子で探す
        ch = sec.get("children", []) or []
        if delete_section_by_id(ch, sid):
            return True
    return False


def build_sections_from_template(template_key: str) -> List[Dict[str, Any]]:
    """テンプレ定義から projects[].sections を生成する（ユーザー編集用の本体）"""
    t = TEMPLATES.get(template_key)
    if not t:
        return []

    def _build(node: Dict[str, Any]) -> Dict[str, Any]:
        sec: Dict[str, Any] = {
            "id": _new_id(),
            "title": node.get("title", "無題セクション"),
            "fields_meta": node.get("fields", []),  # 表示用メタ
            "fields": {},  # 実データ（ユーザー入力）
            "children": [],
        }
        # fields 初期化
        for f in node.get("fields", []):
            k = f.get("key")
            if k:
                sec["fields"][k] = ""

        # children（2階層でも動く。将来はここを深掘りできる）
        for c in node.get("children", []) or []:
            sec["children"].append(_build(c))

        return sec

    return [_build(s) for s in t.get("sections", [])]


# =========================================================
# ユーティリティ（データ）
# =========================================================
def load_data() -> Dict[str, Any]:
    """ローカルJSONからデータを読み込み。なければデフォルト生成。"""
    default = {
        "version": "0.1",
        "settings": {
            "ui_scale": 1.0,
            "theme": "dark",
            "language": "ja",
        },
        "projects": [],
        "tasks": {"daily": [], "weekly": [], "monthly": []},
        "ideas": [],
        "missions": [],
        "logs": [],
        "critique_history": [],
    }

    if not os.path.exists(DATA_FILE):
        return default

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, dict):
                return default
    except Exception:
        return default

    # 既存データにキー補完
    data.setdefault("version", "0.1")
    data.setdefault("settings", default["settings"])
    data.setdefault("projects", [])
    data.setdefault("tasks", default["tasks"])
    data.setdefault("ideas", [])
    data.setdefault("missions", [])
    data.setdefault("logs", [])
    data.setdefault("critique_history", [])

    # 形が壊れてたら復旧
    if not isinstance(data.get("projects"), list):
        data["projects"] = []
    if not isinstance(data.get("ideas"), list):
        data["ideas"] = []
    if not isinstance(data.get("missions"), list):
        data["missions"] = []
    if not isinstance(data.get("logs"), list):
        data["logs"] = []
    if not isinstance(data.get("critique_history"), list):
        data["critique_history"] = []
    if not isinstance(data.get("settings"), dict):
        data["settings"] = default["settings"]
    if not isinstance(data.get("tasks"), dict):
        data["tasks"] = default["tasks"]

    # tasks の中身も補完
    data["tasks"].setdefault("daily", [])
    data["tasks"].setdefault("weekly", [])
    data["tasks"].setdefault("monthly", [])

    return data


def save_data(data: Dict[str, Any]) -> None:
    """安全に保存する（途中で落ちてもJSONが壊れにくい）"""
    tmp_path = f"{DATA_FILE}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, DATA_FILE)
    except Exception as e:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        st.error(f"保存に失敗したよ…: {e}")
        st.caption("よくある原因：フォルダ書き込み権限／OneDrive同期中／ファイルが別アプリでロック中")


# =========================================================
# ユーティリティ（画像）
# =========================================================
def _ensure_dirs() -> None:
    (ASSETS_DIR / "title").mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "concierge").mkdir(parents=True, exist_ok=True)
    (USER_ASSETS_DIR / "title").mkdir(parents=True, exist_ok=True)
    (USER_ASSETS_DIR / "concierge").mkdir(parents=True, exist_ok=True)


def pick_random_image(folder: Path, exts=(".png", ".jpg", ".jpeg", ".webp")) -> Optional[str]:
    if not folder.exists():
        return None
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts]
    if not files:
        return None
    return str(random.choice(files))


def get_display_image(slot: str) -> Optional[str]:
    """
    slot: "title" or "concierge"
    優先順位：ユーザー追加 > 同梱assets
    """
    _ensure_dirs()
    user_img = pick_random_image(USER_ASSETS_DIR / slot)
    if user_img:
        return user_img
    return pick_random_image(ASSETS_DIR / slot)


def _safe_filename(name: str) -> str:
    # Windowsで怪しい文字を軽く潰す（最低限）
    bad = ['\\', '/', ':', '*', '?', '"', '<', '>', '|']
    out = name
    for b in bad:
        out = out.replace(b, "_")
    return out


# =========================================================
# ユーティリティ（プロジェクト）
# =========================================================
def ensure_project_shape(p: Dict[str, Any]) -> None:
    """KeyErrorを防ぎ、旧形式も吸収して同じ形に揃える。"""
    p.setdefault("id", f"proj_{random.randint(100000, 999999)}")
    p.setdefault("meta", {})
    p["meta"].setdefault("project_name", "無題プロジェクト")
    p["meta"].setdefault("genre", "その他")
    p["meta"].setdefault("type", "不明")

    # 旧形式（name）→ 新形式（meta.project_name）へ昇格
    if p.get("name") and p["meta"].get("project_name") in ("無題プロジェクト", "無題", "", None):
        p["meta"]["project_name"] = p["name"]

    p.setdefault("details", {})
    p["details"].setdefault("title", p["meta"]["project_name"])
    p["details"].setdefault("summary", "")

    p.setdefault("progress", {})
    p["progress"].setdefault("percent", 0)
    p["progress"].setdefault("goals", [])

    p.setdefault("tasks", {})
    p["tasks"].setdefault("daily", [])
    p["tasks"].setdefault("weekly", [])
    p["tasks"].setdefault("monthly", [])

    p.setdefault("evals", {})
    p["evals"].setdefault("ai_score", 50)
    p["evals"].setdefault("ai_comment", "")
    p["evals"].setdefault("net_feedback", [])


def get_selected_project(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    proj_id = st.session_state.get("selected_project_id")
    if not proj_id:
        return None
    for p in data.get("projects", []):
        ensure_project_shape(p)
        if p["id"] == proj_id:
            return p
    return None


def set_selected_project(proj_id: str) -> None:
    st.session_state["selected_project_id"] = proj_id


def calculate_overall_progress(data: Dict[str, Any]) -> Dict[str, Any]:
    projects = data.get("projects", [])
    if not projects:
        return {"overall_percent": 0, "task_count": 0, "nearest_deadline": None}

    percents = []
    deadlines: List[date] = []
    for p in projects:
        ensure_project_shape(p)
        percents.append(p["progress"].get("percent", 0))

        for g in p["progress"].get("goals", []):
            dl = g.get("deadline")
            if dl:
                try:
                    deadlines.append(datetime.strptime(dl, "%Y-%m-%d").date())
                except Exception:
                    pass

    overall = int(sum(percents) / len(percents)) if percents else 0
    tasks = data.get("tasks", {})
    task_count = len(tasks.get("daily", [])) + len(tasks.get("weekly", [])) + len(tasks.get("monthly", []))
    nearest = min(deadlines) if deadlines else None
    return {"overall_percent": overall, "task_count": task_count, "nearest_deadline": nearest}


# =========================================================
# CSS 注入
# =========================================================
def inject_css() -> None:
    st.markdown(
        """
<style>
html, body, .stApp { font-size: 17px; background-color: #050910; }
.block-container { padding-top: 1.6rem; padding-bottom: 2rem; }
section[data-testid="stSidebar"] { background-color: #050910; color: #f5f5f5; }
section[data-testid="stSidebar"] * { color: #e5e7eb !important; font-size: 1rem; }
h1 { font-size: 2.3rem !important; margin-bottom: 0.4em; }
h2 { font-size: 1.8rem !important; margin-top: 1.2em; }
h3 { font-size: 1.45rem !important; margin-top: 1em; }
h4 { font-size: 1.25rem !important; }
.stMarkdown, .stText, p, li { color: #e5e7eb; font-size: 1.05rem; line-height: 1.75; }
.stCaption { font-size: 0.95rem; color: #9ca3af; }
textarea, input[type="text"], input[type="date"] {
  background-color: #020617 !important; color: #f9fafb !important;
  font-size: 1.05rem !important; line-height: 1.6;
}
div[data-baseweb="select"] span { color: #f9fafb !important; font-size: 1.05rem; }
div[role="listbox"] { background-color: #020617 !important; }
div[role="option"] { color: #e5e7eb !important; font-size: 1.05rem; }
div[role="option"][aria-selected="true"], div[role="option"]:hover { background-color: #1f2937 !important; }
.stButton>button {
  background-color: #1d4ed8; color: #e5e7eb; border-radius: 999px;
  padding: 0.45rem 1.4rem; font-size: 1.05rem; border: none;
}
.stButton>button:hover { background-color: #2563eb; }
div[data-testid="stMetricValue"] { font-size: 2.3rem !important; font-weight: 700; }
div[data-testid="stMetricLabel"] { font-size: 1rem !important; color: #9ca3af; }
div[data-testid="stProgress"] > div > div { height: 0.6rem; border-radius: 999px; }
div[data-testid="stChatInput"] textarea {
  background-color: #020617 !important; color: #f9fafb !important; font-size: 1.05rem !important;
}
div[data-testid="stChatInput"] textarea::placeholder { color: #9ca3af !important; }
div[data-testid="stChatInput"] label { color: #e5e7eb !important; }
</style>
        """,
        unsafe_allow_html=True,
    )


# =========================================================
# LLM（あっても無くても動く）
# =========================================================
def call_llm(messages: List[Dict[str, str]]) -> str:
    api_key = st.session_state.get("openai_api_key") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return "（ローカル簡易モード）了解。まずは小さく一歩だけ進めよう。"

    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.7,
            max_tokens=400,
        )
        return resp.choices[0].message.content
    except Exception as e:
        return f"APIエラーが発生しちゃったみたい…:{e}"


def suggest_today_step(project: Optional[Dict[str, Any]]) -> str:
    if project is None:
        return "まずは設定ページからプロジェクトを1つ作ってみよう。ジャンルとタイトルだけでもOK。"

    ensure_project_shape(project)
    name = project["meta"].get("project_name", "無題プロジェクト")
    genre = project["meta"].get("genre", "その他")
    summary = project["details"].get("summary", "")
    percent = project["progress"].get("percent", 0)

    messages = [
        {
            "role": "system",
            "content": (
                "あなたはクリエイター向けの優しい制作アシスタントです。"
                "ユーザーが今日すぐに着手できる『小さな一歩』を日本語で1つだけ提案してください。"
                "30〜50文字程度で、タスクとしてそのまま使える文にしてください。"
            ),
        },
        {
            "role": "user",
            "content": (
                f"プロジェクト名: {name}\n"
                f"ジャンル: {genre}\n"
                f"概要: {summary[:300]}\n"
                f"現在の進捗: {percent}%\n"
                "今日の一歩として、今すぐ取りかかれそうな行動案を1つだけ提案して。"
            ),
        },
    ]
    return call_llm(messages)


def concierge_reply(tone: str, user_message: str, current_project: Optional[Dict[str, Any]]) -> str:
    if not user_message.strip():
        return "何か相談したいことを書いてみてね。"

    system_tone = {
        "ルナ（優しく）": "優しく励ましながら、一緒に考えてくれる相棒AIアシスタントとして話してください。",
        "ビジネス": "論理的かつ簡潔なビジネスコンサルタントとして話してください。",
        "寂しげ": "少しナイーブで、静かに寄り添う相手として話してください。",
        "陽": "明るくポジティブなテンション高めの相棒として話してください。",
    }.get(tone, "優しく励ますAIアシスタントとして話してください。")

    proj_info = ""
    if current_project:
        ensure_project_shape(current_project)
        proj_info = (
            f"【現在のプロジェクト】\n"
            f"・名前: {current_project['meta'].get('project_name')}\n"
            f"・ジャンル: {current_project['meta'].get('genre')}\n"
            f"・進捗: {current_project['progress'].get('percent', 0)}%\n"
            f"・概要: {current_project['details'].get('summary', '')[:200]}\n"
        )

    messages = [
        {
            "role": "system",
            "content": (
                f"{system_tone} "
                "相手は個人クリエイターです。説教ではなく、具体的な次の一歩や、心が軽くなる言葉を添えてください。"
            ),
        },
    ]
    if proj_info:
        messages.append({"role": "system", "content": proj_info})
    messages.append({"role": "user", "content": user_message})
    return call_llm(messages)


# =========================================================
# サイドバー部品
# =========================================================
def sidebar_project_list(data: Dict[str, Any]) -> None:
    st.sidebar.markdown("### 📁 プロジェクト一覧")

    projects_by_genre: Dict[str, List[Dict[str, Any]]] = {}
    for p in data.get("projects", []):
        ensure_project_shape(p)
        g = p["meta"].get("genre", "その他")
        projects_by_genre.setdefault(g, []).append(p)

    for genre, plist in projects_by_genre.items():
        with st.sidebar.expander(f"{genre}（{len(plist)}）", expanded=True):
            for p in plist:
                label = p.get("meta", {}).get("project_name") or p.get("name") or "無題"
                if st.button(f"📄 {label}", key=f"sidebar_proj_{p['id']}"):
                    set_selected_project(p["id"])


def header_current_project(project: Optional[Dict[str, Any]]) -> None:
    if not project:
        st.info("現在選択中のプロジェクトはありません。サイドバーか「つづきから」で選んでね。")
        return

    ensure_project_shape(project)
    name = project["meta"].get("project_name") or "無題プロジェクト"

    cols = st.columns([3, 1, 1])
    with cols[0]:
        st.markdown(f"### 📁 {name}")
        st.caption(
            f"ジャンル: {project.get('meta', {}).get('genre', '不明')} / 種別: {project.get('meta', {}).get('type', '不明')}"
        )
    with cols[1]:
        st.metric("進捗", f"{project.get('progress', {}).get('percent', 0)}%")
    with cols[2]:
        goals = project.get("progress", {}).get("goals", [])
        st.metric("目標数", f"{len(goals)}")


# =========================================================
# ページ：コンシェルジュ
# =========================================================
def page_concierge(data: Dict[str, Any]) -> None:
    stats = calculate_overall_progress(data)
    current_project = get_selected_project(data)

    st.title("CreaNova Lab")
    st.caption("クリエイターのための創造支援室。AIは『補助』として、今日の一歩を一緒に決めよう。")

    cols = st.columns([3, 4, 2])
    with cols[0]:
        st.subheader("📊 全体ステータス")
    with cols[1]:
        st.markdown("**総合進捗:**")
        st.progress(stats["overall_percent"])
    with cols[2]:
        st.markdown("**タスク総数:**")
        st.markdown(f"### {stats['task_count']}")
        if stats["nearest_deadline"]:
            st.caption(f"最も近い期限: {stats['nearest_deadline'].isoformat()}")

    st.write("")
    col_img, col_right = st.columns([3, 4])

    with col_img:
        img = get_display_image("concierge")
        if img and os.path.exists(img):
            st.image(img, use_container_width=True)
        else:
            st.caption("（assets/concierge/ に画像を入れるとここに表示されるよ）")

    with col_right:
        st.markdown("#### 🔍 プロジェクト分析")
        if st.button("🔄 最新分析を実行"):
            st.session_state["analysis_message"] = "最新分析に更新したよ。"
        st.caption(st.session_state.get("analysis_message", "（分析をするとここに結果の一言メモが表示されるよ）"))

        st.write("---")
        st.markdown("### 🦶 今日の一手")

        if "today_step_text" not in st.session_state:
            st.session_state["today_step_text"] = suggest_today_step(current_project)

        if st.button("今日の一手を再提案"):
            st.session_state["today_step_text"] = suggest_today_step(current_project)

        st.markdown(f"**まずはこれをやろう：** {st.session_state['today_step_text']}")

        add_cols = st.columns([1, 1, 2])
        with add_cols[0]:
            if st.button("タスクに追加"):
                tasks = data.setdefault("tasks", {})
                tasks.setdefault("daily", [])
                tasks["daily"].append(
                    {
                        "title": st.session_state["today_step_text"],
                        "created_at": datetime.now().isoformat(timespec="seconds"),
                        "done": False,
                        "project_id": current_project["id"] if current_project else None,
                    }
                )
                save_data(data)
                st.success("今日のタスク（Daily）に追加したよ！")
                st.rerun()

        with add_cols[1]:
            st.button("開始 ▶")

        st.write("---")
        st.markdown("### 🗨️ CreaNovaアシスタントと会話")

        col_tone, _ = st.columns([2, 3])
        with col_tone:
            tone = st.selectbox("口調", ["ルナ（優しく）", "ビジネス", "寂しげ", "陽"], index=0, key="concierge_tone")

        if "concierge_chat_history" not in st.session_state:
            st.session_state["concierge_chat_history"] = []

        if st.session_state.get("openai_api_key") or os.environ.get("OPENAI_API_KEY"):
            st.caption("現在：OpenAI API モードで応答中")
        else:
            st.caption("現在：APIキー未設定のためローカル簡易モードで応答中")

        if st.button("履歴をクリア"):
            st.session_state["concierge_chat_history"] = []

        for role, msg in st.session_state["concierge_chat_history"]:
            if role == "user":
                st.markdown(f"**あなた:** {msg}")
            else:
                st.markdown(f"**アシスタント:** {msg}")

        user_input = st.chat_input("相談・雑談なんでもどうぞ（Enterで送信）")
        if user_input is not None and user_input.strip():
            st.session_state["concierge_chat_history"].append(("user", user_input))
            reply = concierge_reply(tone, user_input, current_project)
            st.session_state["concierge_chat_history"].append(("assistant", reply))
            st.rerun()


# =========================================================
# ページ：プロジェクト
# =========================================================
def page_projects(data: Dict[str, Any]) -> None:
    st.title("プロジェクト")
    st.caption("ジャンルとタイトルを決めて、クリエイティブの種をストックしていこう。")

    projects = data.setdefault("projects", [])
    col_left, col_right = st.columns([2, 3])

    with col_left:
        st.subheader("📁 プロジェクト一覧")

        for p in list(projects):
            ensure_project_shape(p)
            col_a, col_b = st.columns([3, 1])
            with col_a:
                if st.button(p["meta"]["project_name"], key=f"proj_btn_{p['id']}"):
                    set_selected_project(p["id"])
            with col_b:
                if st.button("削除", key=f"proj_del_{p['id']}"):
                    projects.remove(p)
                    save_data(data)
                    st.success("プロジェクトを削除したよ。")
                    st.rerun()

        st.write("---")
        st.subheader("➕ 新規プロジェクト（簡易）")

        with st.form("new_project_form"):
            name = st.text_input("プロジェクト名", "")
            genre = st.selectbox("ジャンル", ["ゲーム", "漫画", "二次創作", "小説", "映像作品", "TRPG", "カードゲーム", "その他"])
            ptype = st.text_input("種別（例：個人制作／同人誌／連載案など）", "")
            submitted = st.form_submit_button("作成")

        if submitted and name.strip():
            new_proj = {
                "id": f"proj_{int(datetime.now().timestamp())}_{random.randint(100,999)}",
                "meta": {"project_name": name.strip(), "genre": genre, "type": ptype or "不明"},
                "details": {"title": name.strip(), "summary": ""},
                "progress": {"percent": 0, "goals": []},
                "tasks": {"daily": [], "weekly": [], "monthly": []},
                "evals": {"ai_score": 50, "ai_comment": "", "net_feedback": []},
                "created_at": datetime.now().isoformat(timespec="seconds"),
            }
            projects.append(new_proj)
            save_data(data)
            set_selected_project(new_proj["id"])
            st.success("新しいプロジェクトを作成したよ！")
            st.rerun()

    with col_right:
        st.subheader("✏️ 選択中プロジェクトの概要")
        st.caption(
            "このページは、作品アイデアを分解して考えるためのメインノートです。"
            " 正解はありません。メモ感覚で自由に書いてOKです。"
        )

        p = get_selected_project(data)
                # 追加：section 詳細ビュー
        if st.session_state.get("section_view") == "detail":
            open_id = st.session_state.get("section_open_id")
            sec = find_section_by_id(p.get("sections", []), open_id) if open_id else None

            st.subheader("📌 深掘りノート：詳細")
            st.caption(
                "※ 項目は自由に追加・削除できます。"
                " 正解はありません。思考メモとしてラフに使ってください。"
            )

            if st.button("⬅ 一覧に戻る"):
                st.session_state["section_view"] = "list"
                st.session_state["section_open_id"] = None
                st.rerun()

            if not sec:
                st.error("対象の項目が見つからないよ（削除済みかも）")
                return

            st.text_input("項目名", value=sec.get("title",""), key=f"detail_title_{open_id}")
            # 次回：fields_meta を見て入力欄を全部ここに出す（今は遷移だけ確認）
            st.caption("次回ここに詳細入力欄（メモ/本文/画像/リンク等）を展開するよ。")

            # まずはタイトルだけ反映
            sec["title"] = st.session_state.get(f"detail_title_{open_id}", sec.get("title",""))

            if st.button("💾 この項目を保存"):
                save_data(data)
                st.success("保存したよ！")
                st.rerun()

            st.write("---")
            st.subheader("🗑 この項目を削除")
            if st.button("削除する（確認へ）"):
                st.session_state["confirm_delete_id"] = open_id
                st.rerun()

            return
        if not p:
            st.info("サイドバーか左側の一覧からプロジェクトを選んでね。")
            return

        ensure_project_shape(p)
        p["meta"]["project_name"] = st.text_input("表示名", p["meta"]["project_name"])
        genre_list = ["ゲーム", "漫画", "二次創作", "小説", "映像作品", "TRPG", "カードゲーム", "その他"]
        p["meta"]["genre"] = st.selectbox(
            "ジャンル",
            genre_list,
            index=genre_list.index(p["meta"]["genre"]) if p["meta"]["genre"] in genre_list else 0,
        )
        p["meta"]["type"] = st.text_input("種別", p["meta"]["type"])
        p["details"]["summary"] = st.text_area("概要メモ", p["details"].get("summary", ""), height=200)
        st.write("---")
        st.subheader("🧩 深掘りノート（sections）")
        st.caption("テンプレや追加項目を、ここで編集していくよ。まずは表示＆軽編集から！")

        # もし空なら作るボタン（イラストテンプレだけ簡易対応）
        if not p.get("sections"):
            if p.get("meta", {}).get("genre") == "イラスト":
                if st.button("✨ イラスト基本テンプレで項目を生成"):
                    p["template_id"] = "illustration_basic"
                    p["sections"] = build_sections_from_template("illustration_basic")
                    save_data(data)
                    st.success("生成したよ！")
                    st.rerun()
            else:
                st.info("まだ深掘り項目がないよ（テンプレ追加予定）")

        def _render_section(sec: Dict[str, Any], keybase: str = "") -> None:
            sid = sec.get("id", _new_id())
            title = sec.get("title", "無題")
            fields_meta = sec.get("fields_meta", []) or []
            fields = sec.get("fields", {}) or {}

            with st.expander(f"📌 {title}", expanded=False):
                # 追加：詳細ページへ
                cols_nav = st.columns([1,1,4])
                with cols_nav[0]:
                    if st.button("▶ 詳細を開く", key=f"{keybase}open_{sid}"):
                        st.session_state["section_view"] = "detail"
                        st.session_state["section_open_id"] = sid
                        st.rerun()

                with cols_nav[1]:
                    if st.button("🗑 削除", key=f"{keybase}del_{sid}"):
                        st.session_state["confirm_delete_id"] = sid
                        st.rerun()

                # タイトル編集
                sec["title"] = st.text_input("項目名", value=title, key=f"{keybase}title_{sid}")

                # フィールド編集
                for f in fields_meta:
                    k = f.get("key")
                    if not k:
                        continue
                    label = f.get("label", k)
                    ftype = f.get("type", "text")
                    cur = fields.get(k, "")

                    if ftype == "textarea":
                        fields[k] = st.text_area(label, value=cur, height=120, key=f"{keybase}f_{sid}_{k}")
                    else:
                        fields[k] = st.text_input(label, value=cur, key=f"{keybase}f_{sid}_{k}")

                sec["fields"] = fields

                # 子（サブ項目）
                children = sec.get("children", []) or []
                if children:
                    st.write("#### サブ項目")
                    for ch in children:
                        _render_section(ch, keybase=f"{keybase}ch_{sid}_")
                        
                # 追加：確認削除
                if st.session_state.get("confirm_delete_id") == sid:
                    st.warning("この項目を削除する？（元に戻せないよ）")
                    cdel1, cdel2 = st.columns([1,1])
                    with cdel1:
                        if st.button("削除する", key=f"{keybase}do_del_{sid}"):
                            delete_section_by_id(p["sections"], sid)
                            st.session_state["confirm_delete_id"] = None
                            save_data(data)
                            st.success("削除したよ。")
                            st.rerun()
                    with cdel2:
                        if st.button("やめる", key=f"{keybase}cancel_del_{sid}"):
                            st.session_state["confirm_delete_id"] = None
                            st.rerun()


        # 表示
        for sec in p.get("sections", []) or []:
            _render_section(sec, keybase=f"sec_{p['id']}_")

        # 追加：新しい大項目を足す
        st.write("")
        st.markdown("#### ➕ 項目を追加")
        new_title = st.text_input("新しい項目名（大項目）", "", key=f"add_sec_{p['id']}")
        if st.button("追加", key=f"add_sec_btn_{p['id']}") and new_title.strip():
            p.setdefault("sections", []).append(
                {"id": _new_id(), "title": new_title.strip(), "fields_meta": [], "fields": {}, "children": []}
            )
            save_data(data)
            st.success("追加したよ！")
            st.rerun()


        if st.button("保存", key="proj_save"):
            save_data(data)
            st.success("保存したよ！")
            st.rerun()


# =========================================================
# ページ：進捗・目標
# =========================================================
def page_progress(data: Dict[str, Any]) -> None:
    st.title("進捗・目標")
    st.caption("プロジェクトごとの進捗率と目標を管理しよう。")

    p = get_selected_project(data)
    header_current_project(p)
    st.write("---")
    if not p:
        return

    ensure_project_shape(p)
    percent = st.slider("現在の進捗（ざっくりでOK）", 0, 100, int(p["progress"].get("percent", 0)))
    p["progress"]["percent"] = percent

    st.write("")
    st.subheader("🎯 目標一覧")
    goals = p["progress"].setdefault("goals", [])

    for idx, g in enumerate(list(goals)):
        cols = st.columns([3, 2, 1])
        with cols[0]:
            g["title"] = st.text_input(f"目標{idx+1}", g.get("title", ""), key=f"goal_title_{idx}")
        with cols[1]:
            dl_str = g.get("deadline", "")
            g["deadline"] = st.date_input(
                f"期限{idx+1}",
                datetime.strptime(dl_str, "%Y-%m-%d").date() if dl_str else date.today(),
                key=f"goal_deadline_{idx}",
            ).isoformat()
        with cols[2]:
            if st.button("削除", key=f"goal_del_{idx}"):
                goals.pop(idx)
                save_data(data)
                st.rerun()

    st.write("")
    with st.form("add_goal_form"):
        new_title = st.text_input("新しい目標", "")
        new_deadline = st.date_input("期限", date.today())
        submitted = st.form_submit_button("目標を追加")
    if submitted and new_title.strip():
        goals.append({"title": new_title.strip(), "deadline": new_deadline.isoformat()})
        save_data(data)
        st.success("目標を追加したよ。")
        st.rerun()

    if st.button("変更を保存", key="progress_save"):
        save_data(data)
        st.success("進捗・目標を保存したよ。")
        st.rerun()


# =========================================================
# ページ：カレンダー・タスク
# =========================================================
def page_calendar_tasks(data: Dict[str, Any]) -> None:
    st.title("カレンダー・タスク")
    st.caption("日 / 週 / 月ごとのタスクを一覧管理しよう。")

    tasks = data.setdefault("tasks", {})
    tasks.setdefault("daily", [])
    tasks.setdefault("weekly", [])
    tasks.setdefault("monthly", [])

    tab_daily, tab_weekly, tab_monthly = st.tabs(["日タスク", "週タスク", "月タスク"])

    def _task_block(task_list: List[Dict[str, Any]], key_prefix: str) -> None:
        with st.form(f"{key_prefix}_new"):
            title = st.text_input("新しいタスク", "")
            submitted = st.form_submit_button("追加")
        if submitted and title.strip():
            task_list.append({"title": title.strip(), "created_at": datetime.now().isoformat(timespec="seconds"), "done": False})
            save_data(data)
            st.success("タスクを追加したよ。")
            st.rerun()

        st.write("")
        for idx, t in enumerate(list(task_list)):
            cols = st.columns([0.1, 3, 0.7])
            with cols[0]:
                t["done"] = st.checkbox("", value=t.get("done", False), key=f"{key_prefix}_done_{idx}")
            with cols[1]:
                st.write(t.get("title", ""))
            with cols[2]:
                if st.button("削除", key=f"{key_prefix}_del_{idx}"):
                    task_list.pop(idx)
                    save_data(data)
                    st.rerun()

    with tab_daily:
        _task_block(tasks["daily"], "daily")
    with tab_weekly:
        _task_block(tasks["weekly"], "weekly")
    with tab_monthly:
        _task_block(tasks["monthly"], "monthly")


# =========================================================
# ページ：AI・ネット評価
# =========================================================
def page_ai_eval(data: Dict[str, Any]) -> None:
    st.title("AI・ネット評価")
    st.caption("AIによる自己評価メモや、公開後の反応メモをストックしよう。")

    p = get_selected_project(data)
    header_current_project(p)
    st.write("---")
    if not p:
        return

    ensure_project_shape(p)
    p["evals"]["ai_score"] = st.slider("AI自己評価（主観でOK）", 0, 100, int(p["evals"].get("ai_score", 50)))
    p["evals"]["ai_comment"] = st.text_area("評価メモ", p["evals"].get("ai_comment", ""), height=150)

    st.subheader("📌 ネットの反応メモ（最大10件くらい）")
    feedback: List[str] = p["evals"].setdefault("net_feedback", [])
    
        # --- 追加：sections（深掘り用ノート） ---
    p.setdefault("template_id", "")
    p.setdefault("sections", [])
    if not isinstance(p.get("sections"), list):
        p["sections"] = []


    for idx, fb in enumerate(list(feedback)):
        cols = st.columns([3, 1])
        with cols[0]:
            feedback[idx] = st.text_input(f"メモ{idx+1}", fb, key=f"netfb_{idx}")
        with cols[1]:
            if st.button("削除", key=f"netfb_del_{idx}"):
                feedback.pop(idx)
                save_data(data)
                st.rerun()

    new_fb = st.text_input("新しいメモを追加", "")
    if st.button("メモ追加") and new_fb.strip():
        feedback.append(new_fb.strip())
        save_data(data)
        st.success("メモを追加したよ。")
        st.rerun()

    if st.button("保存", key="ai_eval_save"):
        save_data(data)
        st.success("評価メモを保存したよ。")
        st.rerun()


# =========================================================
# ページ：設定（★ここが今回の修正ポイント：全部この関数の中に入れる）
# =========================================================
def page_settings(data: Dict[str, Any]) -> None:
    st.title("設定")
    st.caption("CreaNova Lab の基本設定。")

    st.subheader("🔑 OpenAI API キー")
    api_val = st.text_input(
        "OpenAI APIキー（セッション中だけ保存・JSONには書き込まれません）",
        value=st.session_state.get("openai_api_key", ""),
        type="password",
    )
    if st.button("APIキーを保存"):
        st.session_state["openai_api_key"] = api_val.strip()
        if api_val.strip():
            st.success("APIキーを保存したよ。")
        else:
            st.info("APIキーが空になったので、ローカル簡易モードに戻るよ。")

    st.write("---")

    # ★ 画像登録UI（ここが前はインデント崩れでグローバルに飛び出してた）
    st.subheader("🖼 画像の登録（タイトル / ホーム）")
    st.caption("タイトル用＝title / ホーム用（コンシェルジュ画面）＝concierge")

    tab1, tab2 = st.tabs(["タイトル用", "ホーム用（コンシェルジュ）"])

    def _upload_to(slot: str) -> None:
        _ensure_dirs()
        up = st.file_uploader("画像を追加（png/jpg/webp）", type=["png", "jpg", "jpeg", "webp"], key=f"upl_{slot}")
        if up is not None:
            safe = _safe_filename(up.name)
            out = USER_ASSETS_DIR / slot / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{safe}"
            out.write_bytes(up.getvalue())
            st.success(f"保存したよ：{out}")

        files = sorted((USER_ASSETS_DIR / slot).glob("*"))
        if files:
            st.caption("登録済み")
            for f in files:
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.write(f.name)
                with c2:
                    if st.button("削除", key=f"del_{slot}_{f.name}"):
                        try:
                            f.unlink()
                        except Exception as e:
                            st.error(e)
                        st.rerun()
        else:
            st.caption("まだ登録がないよ。")

    with tab1:
        _upload_to("title")
    with tab2:
        _upload_to("concierge")

    st.write("---")
    st.subheader("📦 データ管理")

    st.download_button(
        "バックアップをダウンロード（JSON）",
        data=json.dumps(data, ensure_ascii=False, indent=2),
        file_name="creanova_data_backup.json",
        mime="application/json",
        key="download_creanova_backup",
    )

    if st.button("全データを初期化（注意！）"):
        st.warning("本当に初期化する場合は、`creanova_data.json` を手動で削除してね。安全のため自動削除はしていないよ。")


# =========================================================
# タイトル画面
# =========================================================
def page_title_screen() -> None:
    st.markdown(
        """
<style>
.hero {
  padding: 1.8rem 1.6rem;
  border-radius: 1.4rem;
  background: linear-gradient(135deg, rgba(29,78,216,.35), rgba(17,24,39,.9));
  border: 1px solid rgba(148,163,184,.25);
  box-shadow: 0 10px 30px rgba(0,0,0,.35);
}
.hero-title {
  font-size: 2.6rem;
  font-weight: 800;
  letter-spacing: .02em;
  margin: 0 0 .2rem 0;
  color: #f8fafc;
}
.hero-sub {
  font-size: 1.05rem;
  color: #cbd5e1;
  margin: 0 0 1.0rem 0;
  line-height: 1.7;
}
.press-start {
  display: inline-block;
  margin-top: .7rem;
  padding: .35rem .85rem;
  border-radius: 999px;
  background: rgba(2,6,23,.6);
  border: 1px solid rgba(148,163,184,.22);
  color: #e2e8f0;
  font-weight: 700;
  animation: blink 1.2s infinite;
}
@keyframes blink { 0%,100% {opacity: 1;} 50% {opacity: .35;} }
.menu-btn button { width: 100%; padding: 0.75rem 1.1rem !important; font-size: 1.15rem !important; font-weight: 800 !important; border-radius: 1.1rem !important; }
.card { padding: 1rem 1rem; border-radius: 1.1rem; background: rgba(17,24,39,.85); border: 1px solid rgba(148,163,184,.18); }
.mini { font-size: .95rem; color: #cbd5e1; }
</style>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    st.markdown(
        """
<div class="hero">
  <div class="hero-title">🚀 CreaNova Lab</div>
  <div class="hero-sub">
    クリエイターの頭を、整理して、燃やす。<br/>
    今日の“ひとつ”だけ決めて、創作を前に進めよう。
  </div>
  <span class="press-start">PRESS START</span>
</div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    left, right = st.columns([1.2, 1.8], gap="large")

    with left:
        st.subheader("🎮 メニュー")
        st.markdown('<div class="menu-btn">', unsafe_allow_html=True)

        if st.button("✅ はじめから（NEW GAME）", use_container_width=True):
            st.session_state["creanova_mode"] = "new"
            st.session_state["new_wizard_step"] = 1
            st.rerun()

        if st.button("▶ つづきから（CONTINUE）", use_container_width=True):
            st.session_state["creanova_mode"] = "continue"
            st.rerun()

        if st.button("⚙ 設定（SETTINGS）", use_container_width=True):
            st.session_state["creanova_mode"] = "settings"
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

        st.write("")
        st.markdown("#### 🔥 今日の火種")
        tips = [
            "今日は“1ミリ”でいい。進めたら勝ち。",
            "迷ったら“次の1枚”だけ決めよう。",
            "やる気は後から来る。先に着手。",
            "綺麗にしなくていい。出すことが正義。",
        ]
        st.markdown(f'<div class="card"><div class="mini">"{random.choice(tips)}"</div></div>', unsafe_allow_html=True)

    with right:
        img = get_display_image("title")
        if img and os.path.exists(img):
            st.image(img, use_container_width=True)
        else:
            st.caption("（assets/title/ に画像を入れるとここに表示されるよ）")

        st.subheader("🕒 最近のプロジェクト")
        data = load_data()
        projects = data.get("projects", [])
        if not projects:
            st.info("まだプロジェクトがないよ。「はじめから」で作ってみよう。")
        else:
            show = list(reversed(projects))[:3]
            for p in show:
                ensure_project_shape(p)
                name = p["meta"].get("project_name", "無題")
                genre = p["meta"].get("genre", "")
                percent = int(p["progress"].get("percent", 0))

                st.markdown('<div class="card">', unsafe_allow_html=True)
                st.markdown(f"#### 📁 {name}")
                st.caption(f"{genre} / 進捗 {percent}%")
                st.progress(percent)

                cols = st.columns([1, 1, 1.4])
                with cols[0]:
                    if st.button("開く", key=f"title_open_{p['id']}"):
                        st.session_state["selected_project_id"] = p["id"]
                        st.session_state["creanova_mode"] = "app"
                        st.rerun()
                with cols[1]:
                    if st.button("続きへ", key=f"title_go_{p['id']}"):
                        st.session_state["selected_project_id"] = p["id"]
                        st.session_state["creanova_mode"] = "app"
                        st.rerun()
                with cols[2]:
                    st.write("")
                st.markdown("</div>", unsafe_allow_html=True)
                st.write("")


# =========================================================
# つづきから画面
# =========================================================
def page_continue_screen(data: Dict[str, Any]) -> None:
    st.title("▶ つづきから")
    st.caption("開きたいプロジェクトを選んでね。")

    projects = data.get("projects", [])
    if not projects:
        st.info("まだプロジェクトがありません。「はじめから」で作ってみよう。")
        if st.button("🏠 タイトルへ戻る"):
            st.session_state["creanova_mode"] = "title"
            st.rerun()
        return

    def _created(p: Dict[str, Any]) -> str:
        return p.get("created_at") or ""

    show = sorted(projects, key=_created, reverse=True)

    for p in show:
        ensure_project_shape(p)
        pid = p.get("id", "")
        name = p.get("meta", {}).get("project_name") or p.get("name") or "無題プロジェクト"
        genre = p.get("meta", {}).get("genre", "")

        with st.container(border=True):
            st.markdown(f"### 📁 {name}")
            if genre:
                st.caption(f"ジャンル: {genre}")
            if p.get("created_at"):
                st.caption(f"作成: {p['created_at']}")

            cols = st.columns([1, 2, 4])
            with cols[0]:
                if st.button("開く", key=f"continue_open_{pid}"):
                    st.session_state["selected_project_id"] = pid
                    st.session_state["creanova_mode"] = "app"
                    st.rerun()
            with cols[1]:
                if st.button("タイトルへ", key=f"continue_title_{pid}"):
                    st.session_state["creanova_mode"] = "title"
                    st.rerun()

    st.write("")
    if st.button("🏠 タイトルへ戻る"):
        st.session_state["creanova_mode"] = "title"
        st.rerun()


# =========================================================
# はじめから（ウィザード）
# =========================================================
def page_new_wizard(data: dict) -> None:
    st.title("📘 はじめから")
    st.caption("質問に答えるだけで、プロジェクトの“道順”を作るよ。")

    if "new_wizard_step" not in st.session_state:
        st.session_state["new_wizard_step"] = 1
    step = st.session_state["new_wizard_step"]

    if "new_project" not in st.session_state:
        st.session_state["new_project"] = {}
    p = st.session_state["new_project"]

    top = st.columns([1, 1, 3])
    with top[0]:
        if st.button("⬅ 戻る", disabled=(step == 1)):
            st.session_state["new_wizard_step"] = max(1, step - 1)
            st.rerun()
    with top[1]:
        if st.button("🏠 タイトルへ"):
            st.session_state["creanova_mode"] = "title"
            st.session_state.pop("new_wizard_step", None)
            st.session_state.pop("new_project", None)
            st.rerun()

    st.write("---")
    st.progress(step / 6)

        # Step 1
    if step == 1:
        st.subheader("① 何を作る？")
        kind = st.selectbox("カテゴリ", ["イラスト", "漫画", "ゲーム", "文章", "動画", "その他"], index=0)
        p["kind"] = kind

        # 追加：テンプレ選択（今はイラストだけ）
        tkeys = list_templates_for_kind(kind)
        if tkeys:
            labels = [TEMPLATES[k]["label"] for k in tkeys]
            picked = st.selectbox("テンプレ", labels, index=0)
            template_id = tkeys[labels.index(picked)]
            p["template_id"] = template_id
            st.caption("このテンプレを元に、プロジェクトの深掘り項目を自動生成するよ。")
        else:
            p["template_id"] = ""
            st.caption("このカテゴリはテンプレ未対応（後で追加するね）")

        if st.button("次へ ▶", use_container_width=True):
            st.session_state["new_wizard_step"] = 2
            st.rerun()
        return


    if step == 2:
        st.subheader("② どんな種類？")
        options = {
            "イラスト": ["キャラクター", "背景", "一枚絵", "ポスター", "二次創作", "その他"],
            "漫画": ["ネーム", "キャラ設計", "コマ割り", "1話制作", "その他"],
            "ゲーム": ["企画", "プロトタイプ", "レベルデザイン", "UI", "その他"],
            "文章": ["ブログ", "小説", "企画書", "台本", "その他"],
            "動画": ["構成", "台本", "編集", "投稿ルーチン", "その他"],
            "その他": ["自由に作る"],
        }
        subkind = st.selectbox("タイプ", options.get(p.get("kind", "イラスト"), ["その他"]))
        p["subkind"] = subkind
        if st.button("次へ ▶", use_container_width=True):
            st.session_state["new_wizard_step"] = 3
            st.rerun()
        return

    if step == 3:
        st.subheader("③ 目標は？")
        goal = st.text_area(
            "最終目標（自由）",
            value=p.get("goal", ""),
            height=120,
            placeholder="例：1ヶ月でキャラ立ち絵を5体完成 / 週1で投稿 など",
        )
        p["goal"] = goal
        if st.button("次へ ▶", use_container_width=True):
            st.session_state["new_wizard_step"] = 4
            st.rerun()
        return

    if step == 4:
        st.subheader("④ 道順はこれでいい？")
        template = st.selectbox(
            "テンプレ",
            [
                "大ラフ → 資料探し → 詳細ラフ → 下書き → 仕上げ → 添削 → 公開",
                "アイデア → 参考集め → 試作 → 改善 → 完成 → 公開",
                "自由にカスタム（自分で入力）",
            ],
        )
        if template == "自由にカスタム（自分で入力）":
            route = st.text_area("道順（→区切り推奨）", value=p.get("route", ""), height=120)
        else:
            route = template
        p["route"] = route
        if st.button("次へ ▶", use_container_width=True):
            st.session_state["new_wizard_step"] = 5
            st.rerun()
        return

    if step == 5:
        st.subheader("⑤ 頻度は？")
        freq = st.radio("作業頻度", ["毎日", "2日に1回", "週1", "気が向いたら"], horizontal=True)
        p["frequency"] = freq
        if st.button("次へ ▶", use_container_width=True):
            st.session_state["new_wizard_step"] = 6
            st.rerun()
        return

    if step == 6:
        st.subheader("⑥ プロジェクト名は？")
        name = st.text_input("プロジェクト名", value=p.get("name", ""))
        p["name"] = name

        st.write("---")
        st.subheader("✅ 確認")
        st.write(
            {
                "カテゴリ": p.get("kind"),
                "タイプ": p.get("subkind"),
                "目標": p.get("goal"),
                "道順": p.get("route"),
                "頻度": p.get("frequency"),
                "名前": p.get("name"),
            }
        )

        if st.button("🚀 作成してダッシュボードへ", use_container_width=True):
            project_name = (name.strip() or f"無題プロジェクト_{datetime.now().strftime('%Y%m%d_%H%M')}")

            new_project = {
                "id": f"prj_{uuid.uuid4().hex[:10]}",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "name": project_name,
                "meta": {"project_name": project_name, "genre": p.get("kind", "その他"), "type": p.get("subkind", "不明")},
                "details": {"title": project_name, "summary": p.get("goal", "")},
                "progress": {"percent": 0, "goals": []},
                "tasks": {"daily": [], "weekly": [], "monthly": []},
                "evals": {"ai_score": 50, "ai_comment": "", "net_feedback": []},
                "kind": p.get("kind", ""),
                "subkind": p.get("subkind", ""),
                "goal": p.get("goal", ""),
                "route": p.get("route", ""),
                "frequency": p.get("frequency", ""),
                "template_id": p.get("template_id", ""),
                "sections": build_sections_from_template(p.get("template_id", "")),

            }

            data.setdefault("projects", []).append(new_project)
            save_data(data)

            st.session_state["selected_project_id"] = new_project["id"]
            st.session_state["creanova_mode"] = "app"

            st.session_state.pop("new_wizard_step", None)
            st.session_state.pop("new_project", None)

            st.success("プロジェクトを作成したよ！")
            st.rerun()
        return


# =========================================================
# 本編（サイドバー + 各ページ）
# =========================================================
def run_creanova_app() -> None:
    data = load_data()

    st.sidebar.markdown("## 🚀 CreaNova Lab")
    st.sidebar.caption("クリエイター創造支援室")

    with st.sidebar.expander("🧪 システム"):
        if st.button("🏠 タイトルに戻る"):
            st.session_state["creanova_mode"] = "title"
            st.rerun()

    menu = st.sidebar.radio(
        "CreaNova",
        [
            "CreaNovaコンシェルジュ",
            "プロジェクト",
            "進捗・目標",
            "カレンダー・タスク",
            "AI・ネット評価",
            "🎨 AIイラスト添削",
            "🖼 添削ギャラリー",
            "設定",
        ],
    )

    sidebar_project_list(data)

    if menu == "CreaNovaコンシェルジュ":
        page_concierge(data)
    elif menu == "プロジェクト":
        page_projects(data)
    elif menu == "進捗・目標":
        page_progress(data)
    elif menu == "カレンダー・タスク":
        page_calendar_tasks(data)
    elif menu == "AI・ネット評価":
        page_ai_eval(data)
    elif menu == "🎨 AIイラスト添削":
        page_illustration_critique()
    elif menu == "🖼 添削ギャラリー":
        page_critique_gallery()
    else:
        page_settings(data)


# =========================================================
# メイン（入口だけ担当）
# =========================================================
def main() -> None:
    st.set_page_config(page_title="CreaNova Lab", page_icon="🚀", layout="wide")
    inject_css()

    data = load_data()

    if "creanova_mode" not in st.session_state:
        st.session_state["creanova_mode"] = "title"

    mode = st.session_state["creanova_mode"]

    if "section_view" not in st.session_state:
        st.session_state["section_view"] = "list"  # "list" or "detail"
    if "section_open_id" not in st.session_state:
        st.session_state["section_open_id"] = None


    if mode == "title":
        page_title_screen()
        return

    if mode == "settings":
        page_settings(data)
        return

    if mode == "new":
        page_new_wizard(data)
        return

    if mode == "continue":
        page_continue_screen(data)
        return

    run_creanova_app()


if __name__ == "__main__":
    main()
