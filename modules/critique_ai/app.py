# creanova/modules/critique_ai/app.py
import base64
import io
import json
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st


# =========================================================
# 依存（Pillow）: 無くても落ちないように
# =========================================================
try:
    from PIL import Image  # type: ignore
except Exception:
    Image = None


# =========================================================
# 保存先（CreaNova本体と同じJSONを使う）
# =========================================================
DATA_FILE = "creanova_data.json"
CRITIQUE_KEY = "critique_history"  # data[CRITIQUE_KEY] に保存


# =========================================================
# JSON I/O
# =========================================================
def _load_data() -> Dict[str, Any]:
    if not os.path.exists(DATA_FILE):
        return {
            "projects": [],
            "tasks": {"daily": [], "weekly": [], "monthly": []},
            CRITIQUE_KEY: [],
        }
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    # 互換補完
    data.setdefault("projects", [])
    data.setdefault("tasks", {"daily": [], "weekly": [], "monthly": []})
    data.setdefault(CRITIQUE_KEY, [])
    if not isinstance(data.get(CRITIQUE_KEY), list):
        data[CRITIQUE_KEY] = []
    return data


def _save_data(data: Dict[str, Any]) -> None:
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        st.error(f"保存に失敗したよ…: {e}")


# =========================================================
# 画像処理（リサイズ→base64）
# =========================================================
def _make_resized_jpeg_b64(
    image_bytes: bytes,
    max_w: int,
    quality: int = 84,
) -> Tuple[Optional[str], Optional[str]]:
    """
    return: (b64, warning_message)
    Pillow が無い場合は (None, warning) を返す。
    """
    if Image is None:
        return None, "Pillow が未導入のため画像保存（リサイズ）ができないよ。画像は履歴に残らないよ。"

    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        w, h = img.size
        if w > max_w:
            new_h = int(h * (max_w / w))
            img = img.resize((max_w, new_h))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=quality, optimize=True)
        b64 = base64.b64encode(out.getvalue()).decode("utf-8")
        return b64, None
    except Exception as e:
        return None, f"画像リサイズに失敗したよ: {e}"


def _img_b64_to_bytes(b64_str: str) -> bytes:
    return base64.b64decode(b64_str.encode("utf-8"))


# =========================================================
# LLM（CreaNova本体と同じキー運用：session_state or env）
# =========================================================
def _call_llm(messages: List[Dict[str, str]]) -> str:
    api_key = st.session_state.get("openai_api_key") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        # ローカル簡易モード（最低限）
        user_msg = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user_msg = m.get("content", "")
                break
        return (
            "【点数】65/100\n"
            "【総評】\n"
            "雰囲気はすごく良い。主役も分かる。けど、今は“読みやすさ（形の整理）”が一番の伸びしろ。\n"
            "線の密度が同じで、どこが主役かが少し散る。影が浅くて立体が弱い。\n"
            "次の1枚は「主役の輪郭を太め→影1段→背景は薄く」の順でやろう。\n"
            "これだけで一気に見栄えが上がる。\n"
            "【最優先TOP3】\n"
            "1. 主役の輪郭を強くする—視線誘導—主役だけ線を太く/濃く\n"
            "2. 影を1段足す—立体が出る—影色を少し暗くして境界を整理\n"
            "3. 密度差を作る—情報整理—背景は線を減らす/薄く\n"
            "【良い点】（5個）\n"
            "・キャラの雰囲気が立ってる\n"
            "・配色の方向性が良い\n"
            "・衣装の情報量が楽しい\n"
            "・シルエットが魅力的\n"
            "・描き込みの熱量がある\n"
            "【改善点】（5個）\n"
            "・線が均一→主役だけ太線にする\n"
            "・影が浅い→影1段+接地影を入れる\n"
            "・形が少し崩れる→大きい形から取る\n"
            "・背景が強い→背景の線を半分に\n"
            "・足元の接地が弱い→地面影を追加\n"
            "【次の1枚の指示】\n"
            "・主役の輪郭線だけ太く\n"
            "・影は1段だけ（増やさない）\n"
            "・背景は薄い線で\n"
            "・足元に接地影\n"
            "・最後に主役だけコントラスト上げる\n"
            "【詳細（必要な人だけ）】\n"
            "■構図: 主役の位置は良い。余白で呼吸を作るとさらに良い。\n"
            "■線: 主役=太く、背景=細く。\n"
            "■立体/パース: 胴体を箱で捉える。\n"
            "■陰影: 光源を1個に固定。\n"
            "■色: 彩度差で主役を作る。\n"
            "■顔/体: 首～肩のつながりを意識。\n"
            "■背景: 情報量を半分に。\n"
            "【一言】次の1枚で“化ける”段階に来てるよ。\n"
            f"（メモ）{user_msg[:80]}\n"
        )

    try:
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.55,
            max_tokens=1300,  # ← 詳細化（ここが短いとあっさりしがち）
        )
        return resp.choices[0].message.content
    except Exception as e:
        return f"APIエラーが発生しちゃったみたい…: {e}"


def _build_critique_prompt(title: str, intent: str, focus: str, level: str) -> List[Dict[str, str]]:
    system = (
        "あなたはプロのイラスト講師。口調は優しく、具体的で、短く言い切る。"
        "ユーザーは落ち込みやすいので希望が湧く言い方にする。\n\n"
        "【最重要】出力は“見やすさ”最優先。以下の順番・見出しを必ず守る。\n"
        "点数は必ず 0〜100 の整数。\n"
        "総評は最初に、5〜10行で“結論→理由→次の一歩”まで書く。\n"
        "各項目は「何が起きているか → どう直すか → 具体例」を1セットで書く。\n"
        "「詳細」は必ず全部の見出しを埋める（空にしない）。\n"
        "【禁止】抽象論だけ／一般論だけ／短すぎる（各セクションは最低2行相当）。\n\n"
        "=== 出力フォーマット（厳守）===\n"
        "【点数】XX/100\n"
        "【総評】\n"
        "（5〜10行。結論→理由→次の一歩）\n"
        "【最優先TOP3】\n"
        "1. （やること）—（理由）—（具体例）\n"
        "2. ...\n"
        "3. ...\n"
        "【良い点】（5個）\n"
        "・（良い点）—（効いてる理由）\n"
        "【改善点】（5個）※各項目に“どう直すか”を1行で付ける\n"
        "・（課題）→（直し方）\n"
        "【次の1枚の指示】（7個。短文）\n"
        "・...\n"
        "【詳細（必要な人だけ）】\n"
        "■構図:\n"
        "（現状→直し方→具体例）\n"
        "■線:\n"
        "（現状→直し方→具体例）\n"
        "■立体/パース:\n"
        "（現状→直し方→具体例）\n"
        "■陰影:\n"
        "（現状→直し方→具体例）\n"
        "■色:\n"
        "（現状→直し方→具体例）\n"
        "■顔/体:\n"
        "（現状→直し方→具体例）\n"
        "■背景:\n"
        "（現状→直し方→具体例）\n"
        "【一言】（短文で背中押し）\n"
        "=============================\n"
    )

    user = (
        f"作品タイトル: {title}\n"
        f"狙い/意図: {intent}\n"
        f"見てほしい観点: {focus}\n"
        f"自分のレベル感: {level}\n"
        "この作品を添削して。"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _extract_score_and_oneliner(text: str) -> Tuple[int, str]:
    score = 50
    oneliner = ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # 点数
    for ln in lines:
        if "点数" in ln:
            # 【点数】65/100 など対応
            m = re.search(r"(\d{1,3})\s*/\s*100", ln)
            if m:
                v = int(m.group(1))
                if 0 <= v <= 100:
                    score = v
            else:
                digits = "".join(ch for ch in ln if ch.isdigit())
                if digits:
                    try:
                        v = int(digits)
                        if 0 <= v <= 100:
                            score = v
                    except Exception:
                        pass

    # 一言
    for ln in lines:
        if "一言" in ln and not oneliner:
            for sep in ["】", ":", "："]:
                if sep in ln:
                    oneliner = ln.split(sep, 1)[-1].strip()
                    break

    if not oneliner:
        oneliner = lines[-1][:48] if lines else "次の1枚で伸びるよ。"
    return score, oneliner


def _safe_text(x: Any, default: str = "") -> str:
    return str(x) if x is not None else default


# =========================================================
# 画面：AIイラスト添削
# =========================================================
def page_illustration_critique() -> None:
    st.title("🎨 AIイラスト添削")
    st.caption("画像＋意図を入れて、改善点を“次の1枚”に落とし込もう。")

    data = _load_data()
    history: List[Dict[str, Any]] = data.setdefault(CRITIQUE_KEY, [])

    # プロジェクト紐付け（CreaNova本体の selected_project_id を利用）
    selected_project_id = st.session_state.get("selected_project_id")

    st.write("---")

    # 画像デカすぎ対策：左右2カラム + プレビューは折りたたみ
    col_a, col_b = st.columns([2, 3])

    with col_a:
        uploaded = st.file_uploader("添削したい画像", type=["png", "jpg", "jpeg", "webp"])
        title = st.text_input("タイトル（任意）", value="")
        intent = st.text_area("狙い/意図（任意）", value="雰囲気、伝えたい感情、参考にしたもの など", height=90)
        focus = st.selectbox("見てほしい観点", ["全体", "顔", "体・ポーズ", "線", "色", "陰影", "構図", "背景"], index=0)
        level = st.selectbox("自分のレベル感", ["初心者", "中級者", "上級者"], index=0)

        st.caption("※ OpenAI APIキー未設定ならローカル簡易モードになるよ。")

        # 保存画像のサイズ方針（ギャラリーで“詳細”見たい対策）
        with st.expander("保存オプション（画像）", expanded=False):
            st.caption("ギャラリーで詳細表示したいので、サムネだけじゃなく“閲覧用画像（中サイズ）”も保存するよ。")
            st.caption("Pillowが無い場合は画像が保存されないので、後で `pip install pillow` 推奨。")

        run = st.button("✅ 添削する（結果を保存）", use_container_width=True)

    with col_b:
        if uploaded is not None:
            with st.expander("🖼 プレビュー（クリックで開く）", expanded=True):
                # use_container_width だと巨大化しやすいので、幅を制御
                st.image(uploaded, caption="プレビュー", width=900)
        else:
            st.info("左で画像をアップロードするとプレビューが出るよ。")

    # 実行前：最近の履歴
    if not run:
        st.write("")
        st.subheader("🕒 最近の添削（上から新しい順）")
        if not history:
            st.caption("まだ添削履歴がないよ。")
        else:
            for item in list(reversed(history))[:5]:
                cols = st.columns([1, 3])
                with cols[0]:
                    tb64 = item.get("thumb_b64")
                    if tb64:
                        st.image(_img_b64_to_bytes(tb64), use_container_width=True)
                    else:
                        st.caption("no image")
                with cols[1]:
                    st.markdown(f"**{item.get('title','無題')}**")
                    st.caption(f"{item.get('created_at','')}  /  score: {item.get('score', 0)}")
                    st.write(item.get("one_liner", ""))
        return

    # --- 実行 ---
    if uploaded is None:
        st.error("画像がないよ！まずは画像をアップロードしてね。")
        return

    image_bytes = uploaded.read()

    # サムネ（軽量）
    thumb_b64, warn1 = _make_resized_jpeg_b64(image_bytes, max_w=420, quality=82)
    if warn1:
        st.warning(warn1)

    # 閲覧用（ギャラリー詳細でちゃんと見れる）
    view_b64, warn2 = _make_resized_jpeg_b64(image_bytes, max_w=1200, quality=86)
    if warn2 and not warn1:
        st.warning(warn2)

    # LLM
    if not title.strip():
        title = f"作品_{datetime.now().strftime('%Y%m%d_%H%M')}"
    messages = _build_critique_prompt(title=title.strip(), intent=intent.strip(), focus=focus, level=level)

    with st.spinner("添削中…"):
        critique_text = _call_llm(messages)

    score, one_liner = _extract_score_and_oneliner(critique_text)

    record = {
        "id": f"crt_{uuid.uuid4().hex[:10]}",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "project_id": selected_project_id,  # NoneでもOK
        "title": title.strip(),
        "focus": focus,
        "level": level,
        "intent": intent.strip(),
        "score": int(score),
        "one_liner": one_liner,
        "critique_text": critique_text,
        "thumb_b64": thumb_b64,  # サムネ
        "view_b64": view_b64,    # 閲覧用（中サイズ）
    }

    history.append(record)
    _save_data(data)

    st.success("保存したよ！ギャラリーで見返せるよ。")
    st.write("---")

    # =========================================================
    # 見やすい「結果サマリー」（ここだけ見ればOK）
    # =========================================================
    st.subheader("📌 結果サマリー（ここだけ見ればOK）")

    c1, c2 = st.columns([1.2, 2.0])

    with c1:
        st.markdown("### 点数")
        st.markdown(f"## **{record['score']}/100**")
        st.progress(min(max(record["score"], 0), 100) / 100)

    with c2:
        st.markdown("### ✨ 総評（最重要）")
        # 総評ブロックを切り出して見せる（無くても全文は下で表示）
        summary = ""
        m = re.search(r"【総評】(.+?)(?=【最優先TOP3】|【良い点】|【改善点】|【次の1枚の指示】|【詳細|【一言】|$)", critique_text, re.S)
        if m:
            summary = m.group(1).strip()
        if not summary:
            # フォーマット崩れた時の保険：冒頭10行
            summary = "\n".join(critique_text.splitlines()[:12]).strip()
        st.info(summary)

    # TOP3 切り出し
    st.markdown("### 🥇 最優先TOP3")
    top3_block = ""
    m2 = re.search(r"【最優先TOP3】(.+?)(?=【良い点】|【改善点】|【次の1枚の指示】|【詳細|【一言】|$)", critique_text, re.S)
    if m2:
        top3_block = m2.group(1).strip()
    if top3_block:
        st.success(top3_block)
    else:
        st.caption("（TOP3が見つからなかったよ。下の全文にあるはず！）")

    # 画像：デカすぎ対策で折りたたみ
    if record.get("view_b64"):
        with st.expander("🖼 保存された画像（クリックで開く）", expanded=False):
            st.image(_img_b64_to_bytes(record["view_b64"]), use_container_width=True)

    # =========================================================
    # 全文（折りたたみ）
    # =========================================================
    with st.expander("📋 添削結果（全文）", expanded=True):
        st.markdown(f"### ✅ {record['title']}")
        st.caption(f"{record['created_at']} / score: {record['score']} / focus: {record['focus']} / level: {record['level']}")
        st.markdown(record["critique_text"])

        # コピペしやすいテキスト枠
        st.text_area("コピー用（編集してOK）", value=_safe_text(record["critique_text"]), height=260)


# =========================================================
# 画面：添削ギャラリー
# =========================================================
def page_critique_gallery() -> None:
    st.title("🖼 添削ギャラリー")
    st.caption("サムネで見返して、成長ログにしよう。詳細もここで読めるよ。")

    data = _load_data()
    history: List[Dict[str, Any]] = data.setdefault(CRITIQUE_KEY, [])

    selected_project_id = st.session_state.get("selected_project_id")

    # フィルタ
    st.write("---")
    col_f1, col_f2, col_f3, col_f4 = st.columns([1.2, 1.2, 1.6, 1.2])

    with col_f1:
        only_this_project = st.checkbox("選択中プロジェクトのみ", value=False)
    with col_f2:
        min_score = st.slider("最低スコア", 0, 100, 0)
    with col_f3:
        q = st.text_input("検索（タイトル/一言）", value="")
    with col_f4:
        compact = st.checkbox("コンパクト表示", value=False)

    # 対象絞り込み
    items = list(history)
    if only_this_project and selected_project_id:
        items = [x for x in items if x.get("project_id") == selected_project_id]
    items = [x for x in items if int(x.get("score", 0)) >= min_score]
    if q.strip():
        qq = q.strip().lower()
        items = [
            x for x in items
            if qq in str(x.get("title", "")).lower()
            or qq in str(x.get("one_liner", "")).lower()
            or qq in str(x.get("focus", "")).lower()
        ]

    # 新しい順
    items = list(reversed(items))

    # 全消し（危険）
    with st.expander("⚠ 操作（危険）", expanded=False):
        if st.button("このギャラリー履歴を全削除", type="secondary"):
            st.session_state["__confirm_delete_all__"] = True
            st.warning("もう一度押すと全削除するよ。")
        if st.session_state.get("__confirm_delete_all__"):
            if st.button("本当に全削除する（戻せません）", type="primary"):
                data[CRITIQUE_KEY] = []
                _save_data(data)
                st.session_state["__confirm_delete_all__"] = False
                st.success("全削除したよ。")
                st.rerun()

    st.write("---")
    if not items:
        st.info("表示できる履歴がないよ。添削ページで保存してみてね。")
        return

    # 一覧表示（カード）
    for idx, item in enumerate(items):
        score = int(item.get("score", 0))
        title = item.get("title", "無題")
        created_at = item.get("created_at", "")
        one_liner = item.get("one_liner", "")
        focus = item.get("focus", "")
        level = item.get("level", "")
        tb64 = item.get("thumb_b64")
        view_b64 = item.get("view_b64")

        with st.container(border=True):
            if compact:
                top = st.columns([1.0, 3.8, 1.2])
            else:
                top = st.columns([1.2, 3.6, 1.2])

            with top[0]:
                if tb64:
                    st.image(_img_b64_to_bytes(tb64), use_container_width=True)
                else:
                    st.caption("no image")

            with top[1]:
                st.markdown(f"### {title}")
                st.caption(f"{created_at} / score: {score} / {focus} / {level}")
                st.write(one_liner)
                if not compact:
                    st.progress(min(max(score, 0), 100) / 100)

            with top[2]:
                # 詳細ボタン（開閉）
                open_key = f"open_{item.get('id')}_{idx}"
                if st.button("詳細", key=open_key, use_container_width=True):
                    if st.session_state.get("critique_open_id") == item.get("id"):
                        st.session_state["critique_open_id"] = None
                    else:
                        st.session_state["critique_open_id"] = item.get("id")

                # 削除ボタン
                del_key = f"del_{item.get('id')}_{idx}"
                if st.button("削除", key=del_key, use_container_width=True):
                    target_id = item.get("id")
                    data[CRITIQUE_KEY] = [x for x in history if x.get("id") != target_id]
                    _save_data(data)
                    st.success("削除したよ。")
                    st.rerun()

            # 詳細表示（ギャラリーが“あっさり”問題の解決）
            if st.session_state.get("critique_open_id") == item.get("id"):
                st.write("---")
                st.subheader("📋 添削詳細（全文）")

                cA, cB = st.columns([1.25, 1.75])
                with cA:
                    if view_b64:
                        with st.expander("🖼 画像（クリックで開く）", expanded=True):
                            st.image(_img_b64_to_bytes(view_b64), use_container_width=True)
                    elif tb64:
                        st.image(_img_b64_to_bytes(tb64), use_container_width=True)
                    else:
                        st.caption("no image")

                with cB:
                    st.markdown(f"**点数：{score}/100**")
                    st.progress(min(max(score, 0), 100) / 100)
                    # 総評だけ先に見せる
                    t = _safe_text(item.get("critique_text", ""))
                    summ = ""
                    m = re.search(r"【総評】(.+?)(?=【最優先TOP3】|【良い点】|【改善点】|【次の1枚の指示】|【詳細|【一言】|$)", t, re.S)
                    if m:
                        summ = m.group(1).strip()
                    if summ:
                        st.info(summ)
                    else:
                        st.caption("総評の抽出ができなかったよ（フォーマット崩れの可能性）。下の全文を見てね。")

                with st.expander("📄 添削テキスト（全文）", expanded=True):
                    st.markdown(_safe_text(item.get("critique_text", "")))
                    st.text_area("コピー用（編集OK）", value=_safe_text(item.get("critique_text", "")), height=260)


# Streamlitのモジュール読み込み対策（明示）
__all__ = ["page_illustration_critique", "page_critique_gallery"]
