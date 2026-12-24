"""YouTube 用メタデータ（*_metadata.md）と講義リストから、サイトのページを自動生成する。

使い方（website/ フォルダで実行）:
    .venv/bin/python scripts/sync_site.py

読み込むもの:
    ../episodes/*/output/*_metadata.md        … β版の各回
    ../lectures/b*/output/b*_metadata.md      … 案B（入門講座）の各回
    ../docs/planB_lecture_list.md             … 案B 講義リスト（全41回）
    ../publishing/thumbnails/<id>_thumb.png   … サムネイル（あれば）
    videos.yml                                … 公開済み YouTube URL（あれば動画を埋め込む）

書き出すもの（自動生成：直接編集しても次回の実行で上書きされる）:
    docs/beta/index.md, docs/beta/<id>.md
    docs/planb/roadmap.md, docs/planb/episodes.md, docs/planb/<id>.md
    docs/exercises/review.md, docs/exercises/prints.md
    docs/assets/thumbs/*.png, docs/assets/channel_icon.png
"""

from __future__ import annotations

import html
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import yaml

SITE = Path(__file__).resolve().parent.parent
PROJECT = SITE.parent
DOCS = SITE / "docs"

AUTO_NOTE = "<!-- 自動生成ファイル（scripts/sync_site.py）。直接編集せず、元のメタデータを直してから再実行すること。 -->\n\n"

# β版の並び順とフェーズ分け（ここに無い回は最後の「その他」に入る）
BETA_PHASES: list[tuple[str, str, list[str]]] = [
    (
        "Phase 1：論理と集合",
        "必要条件・十分条件、同値変形、「すべて ∀」と「ある ∃」、ド・モルガンの法則。",
        ["ep01", "ep01b", "ep01c", "ep02", "ep02b", "ep02c", "ep03", "ep03b", "ep03c",
         "phase1_complete", "phase1_supplement", "phase1_logic_complete"],
    ),
    (
        "Phase 2：写像としての関数・軌跡・領域",
        "関数を写像として見直し、像・逆像・通過領域を順像法と逆像法で統一的に扱う。",
        ["ep04", "ep04b", "ep04c", "ep05", "ep05b", "ep05c",
         "ep06", "ep06b", "ep06c", "ep06d", "ep07", "phase2_complete"],
    ),
    (
        "Phase 3：ベクトル・空間・極限",
        "斜交座標、空間図形の断面、極限と漸化式。",
        ["ep08", "ep09", "ep09b", "ep10"],
    ),
]
SKIP_IDS = {"phase1_ch01", "phase1_ch02", "phase1_ch03"}  # 完全講義の章別分割版（本編と重複）


@dataclass
class Episode:
    id: str
    series: str  # "beta" | "planb"
    title: str
    lead: list[str] = field(default_factory=list)  # テーマ／ゴールの箇条書き
    lead_heading: str = ""
    chapters: list[str] = field(default_factory=list)
    problem: list[str] = field(default_factory=list)
    point: list[str] = field(default_factory=list)
    thumb: str | None = None  # docs からの相対パス


# ---------------------------------------------------------------- 読み込み


def parse_metadata(path: Path, series: str) -> Episode:
    text = path.read_text(encoding="utf-8")
    ep_id = path.name.removesuffix("_metadata.md")
    m = re.search(r"^# (.+)$", text, re.M)
    title = m.group(1).strip() if m else ep_id
    body_m = re.search(r"```text\n(.*?)```", text, re.S)
    body = body_m.group(1) if body_m else ""

    # 「━━━ / ■ 見出し / ━━━」で区切られた節に分ける
    sections: dict[str, list[str]] = {}
    current = None
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("━"):
            continue
        if s.startswith("■"):
            current = s.lstrip("■ ").strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line.rstrip())

    ep = Episode(id=ep_id, series=series, title=title)
    for name, lines in sections.items():
        lines = [l for l in lines if l.strip()]
        if "テーマ" in name or "ゴール" in name:
            ep.lead_heading = "この回のゴール" if "ゴール" in name else "この動画のテーマ"
            ep.lead = [l.strip().lstrip("・") for l in lines]
        elif "目次" in name:
            ep.chapters = [l.strip() for l in lines]
        elif "復習問題" in name:
            mode = None
            for l in lines:
                if l.strip() == "【問題】":
                    mode = "p"
                elif l.strip() == "【ポイント】":
                    mode = "q"
                elif mode == "p":
                    ep.problem.append(l.strip())
                elif mode == "q":
                    ep.point.append(l.strip())
    return ep


def collect() -> tuple[dict[str, Episode], dict[str, Episode]]:
    beta: dict[str, Episode] = {}
    for p in sorted(PROJECT.glob("episodes/*/output/*_metadata.md")):
        ep = parse_metadata(p, "beta")
        if ep.id not in SKIP_IDS:
            beta[ep.id] = ep
    planb: dict[str, Episode] = {}
    for p in sorted(PROJECT.glob("lectures/b*/output/b*_metadata.md")):
        ep = parse_metadata(p, "planb")
        planb[ep.id] = ep
    return beta, planb


def load_videos() -> dict[str, str]:
    f = SITE / "videos.yml"
    if not f.exists():
        return {}
    data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    return {str(k): str(v) for k, v in data.items() if v}


def pdf_link(ep_id: str, from_dir: str) -> str | None:
    """docs/exercises/pdf/<id>_review.pdf があれば、from_dir（docs からの相対フォルダ）から見たリンクを返す。"""
    if not (DOCS / "exercises" / "pdf" / f"{ep_id}_review.pdf").exists():
        return None
    up = "../" * len(Path(from_dir).parts) if from_dir else ""
    return f"{up}exercises/pdf/{ep_id}_review.pdf"


def youtube_id(url: str) -> str | None:
    m = re.search(r"(?:youtu\.be/|v=|/embed/|/live/|/shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


# ---------------------------------------------------------------- 書き出し


_TEX_PLAIN = (("\\Rightarrow", "⇒"), ("\\iff", "⇔"), ("\\forall", "∀"), ("\\exists", "∃"), ("\\land", "∧"),
              ("\\lor", "∨"), ("\\neg", "¬"), ("\\lvert", "|"), ("\\rvert", "|"), ("\\ne", "≠"), ("\\le", "≦"),
              ("\\ge", "≧"), ("\\cap", "∩"), ("\\cup", "∪"), ("\\subset", "⊂"), ("\\in", "∈"), ("\\theta", "θ"),
              ("\\ ", " "), ("\\,", " "))


def plain_tex(s: str) -> str:
    """概要欄由来の文に LaTeX が生で混ざっているとき、読める記号に直す（2026-12-24：#06c で \\Rightarrow が出たため）。"""
    for a, b in _TEX_PLAIN:
        s = s.replace(a, b)
    return re.sub(r" {2,}", " ", s).strip()


def md_escape(s: str) -> str:
    """プレーンテキストを Markdown として安全に表示する（* _ $ などが記法と誤認されないように）。"""
    s = plain_tex(s)
    return re.sub(r"([\\`*_\[\]$#|])", r"\\\1", s)


def lines_block(lines: list[str]) -> str:
    return "  \n".join(md_escape(l) for l in lines)


def copy_assets(eps: list[Episode]) -> None:
    thumbs = DOCS / "assets" / "thumbs"
    thumbs.mkdir(parents=True, exist_ok=True)
    branding = PROJECT / "publishing" / "branding"
    shutil.copy2(branding / "channel_icon.png", DOCS / "assets" / "channel_icon.png")
    shutil.copy2(branding / "channel_banner.png", DOCS / "assets" / "channel_banner.png")
    for ep in eps:
        src = PROJECT / "publishing" / "thumbnails" / f"{ep.id}_thumb.png"
        if src.exists():
            shutil.copy2(src, thumbs / src.name)
            ep.thumb = f"assets/thumbs/{src.name}"


def card(ep: Episode, href: str, depth: int) -> str:
    up = "../" * depth
    img = f"{up}{ep.thumb}" if ep.thumb else f"{up}assets/channel_banner.png"
    title = html.escape(re.sub(r"^【[^】]+】", "", ep.title).strip())
    return (
        f'<a class="ep-card" href="{href}">'
        f'<img src="{img}" alt="" loading="lazy">'
        f'<div class="ep-body"><span class="ep-id">{ep.id}</span><br>{title}</div></a>'
    )


def episode_page(ep: Episode, videos: dict[str, str], back: str) -> str:
    out = [AUTO_NOTE, f"# {md_escape(ep.title)}\n"]
    vid = youtube_id(videos.get(ep.id, ""))
    if vid:
        out.append(
            f'<div class="video-embed"><iframe src="https://www.youtube-nocookie.com/embed/{vid}" '
            f'title="YouTube video" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" '
            f"allowfullscreen></iframe></div>\n"
        )
    elif ep.thumb:
        out.append(f"![サムネイル](../{ep.thumb})\n")
        out.append('!!! note "動画は近日公開予定です"\n')
    if ep.lead:
        out.append(f"## {ep.lead_heading}\n")
        out.extend(f"- {md_escape(l)}" for l in ep.lead)
        out.append("")
    if ep.chapters:
        out.append("## 目次（チャプター）\n")
        out.append(lines_block(ep.chapters) + "\n")
    if ep.problem:
        out.append("## 復習問題\n")
        pdf = pdf_link(ep.id, ep.series)
        if pdf:
            out.append(f"[:material-file-pdf-box: 復習プリント（PDF・解答つき）]({pdf}){{ .md-button }}\n")
        out.append(lines_block(ep.problem) + "\n")
        if ep.point:
            out.append('??? tip "ポイント・答え（クリックで開く）"')
            for l in ep.point:
                out.append(f"    {md_escape(l)}  ")
            out.append("")
    out.append(f"\n[← 一覧に戻る]({back})\n")
    return "\n".join(out)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_beta(beta: dict[str, Episode], videos: dict[str, str]) -> None:
    d = DOCS / "beta"
    if d.exists():
        shutil.rmtree(d)
    out = [
        AUTO_NOTE,
        "# β版（試験運用シリーズ）\n",
        "チャンネル立ち上げ時に試験公開したシリーズです。"
        "「思考の骨格は大学数学（論理・集合・写像）で、計算の道具は高校数学で」という方針で、"
        "難関大入試の典型テーマを 10〜15 分で解説しています。\n",
        '!!! info "はじめて見る人へ"\n'
        "    基礎から順番に学びたい人は、β版の内容を1から組み直した"
        " [入門講座](../planb/index.md) がおすすめです。\n",
    ]
    placed: set[str] = set()
    phases = [*BETA_PHASES, ("その他", "", [i for i in beta if i not in {x for _, _, ids in BETA_PHASES for x in ids}])]
    for name, desc, ids in phases:
        eps = [beta[i] for i in ids if i in beta]
        if not eps:
            continue
        out.append(f"## {name}\n")
        if desc:
            out.append(desc + "\n")
        out.append('<div class="ep-grid">')
        for ep in eps:
            out.append(card(ep, f"{ep.id}/", 1))
            placed.add(ep.id)
        out.append("</div>\n")
    write(d / "index.md", "\n".join(out))
    for ep in beta.values():
        write(d / f"{ep.id}.md", episode_page(ep, videos, "index.md"))


def split_row(row: str) -> list[str]:
    """Markdown 表の1行をセルに分ける（$...$ の中の | では分けない）。"""
    cells, buf, in_math = [], "", False
    for ch in row.strip().strip("|"):
        if ch == "$":
            in_math = not in_math
        if ch == "|" and not in_math:
            cells.append(buf.strip())
            buf = ""
        elif ch == "|":
            buf += r"\vert "  # 表の区切りと誤認されないよう、数式中の | は \vert に置き換える
        else:
            buf += ch
    cells.append(buf.strip())
    return cells


def build_planb(planb: dict[str, Episode], videos: dict[str, str]) -> None:
    d = DOCS / "planb"
    for old in d.glob("b*.md"):
        old.unlink()

    # --- 講義リスト（docs/planB_lecture_list.md の表を読み取る）
    src = (PROJECT / "docs" / "planB_lecture_list.md").read_text(encoding="utf-8")
    out = [
        AUTO_NOTE,
        "# 講義リスト（全41回）\n",
        "番号順に見れば、教科書レベルから難関大の答案を読める（自力で書ける）レベルまで届くように並べています。"
        "★ はβ版にない新しい回です。タイトルは仮のものを含みます。\n",
        "| 状態 | 意味 |\n| :---: | :--- |\n| ✅ | 公開済み・公開準備完了（クリックで回のページへ） |\n| 🛠 | 制作中 |\n| ・ | 制作予定 |\n",
    ]
    section = None
    for line in src.splitlines():
        if line.startswith("## 付録"):
            break
        h = re.match(r"^## ((?:第0回|パート\d).*)$", line)
        if h:
            section = h.group(1)
            out.append(f"\n## {section}\n")
            out.append("| 回 | タイトル | この回のゴール・内容 | 状態 |")
            out.append("| :---: | :--- | :--- | :---: |")
            continue
        if section and line.startswith("| #"):
            # 元の表に書かれた内部メモ（<br> 以降の完成日・フォルダ名など）は公開しない
            cells = [re.split(r"<br\s*/?>", c)[0].strip() for c in split_row(line)]
            m_num = re.search(r"(\d+)([a-z]?)", cells[0])  # 「#02b」のような枝番つきの回にも対応
            bid = f"b{int(m_num.group(1)):02d}{m_num.group(2)}"
            folder = next(iter(PROJECT.glob(f"lectures/{bid}_*")), None)
            if bid in planb:
                status = f"[✅]({bid}.md)"
                title = f"[{cells[1]}]({bid}.md)"
            elif folder is not None:
                status, title = "🛠", cells[1]
            else:
                status, title = "・", cells[1]
            goal = cells[2] if len(cells) > 2 else ""
            if section.startswith("パート7") and len(cells) > 2:
                goal = f"{cells[1]}（到達目標 {cells[2]} を読む）"
                title = f"総仕上げ：{cells[1]}"
            out.append(f"| {cells[0]} | {title} | {goal} | {status} |")
    write(d / "roadmap.md", "\n".join(out) + "\n")

    # --- 公開済みの回（カード一覧）
    out = [AUTO_NOTE, "# 公開済みの回\n"]
    if planb:
        out.append('<div class="ep-grid">')
        out.extend(card(ep, f"../{ep.id}/", 2) for ep in planb.values())
        out.append("</div>\n")
    else:
        out.append("まだ公開済みの回はありません。\n")
    out.append("全体の計画は [講義リスト](roadmap.md) を見てください。\n")
    write(d / "episodes.md", "\n".join(out))
    for ep in planb.values():
        write(d / f"{ep.id}.md", episode_page(ep, videos, "episodes.md"))


def build_review(beta: dict[str, Episode], planb: dict[str, Episode]) -> None:
    out = [
        AUTO_NOTE,
        "# 復習問題まとめ\n",
        "各回の概要欄に載せている「今日の復習問題」を1ページに集めました。"
        "まず自分で解いてから、「ポイント・答え」を開いて確かめましょう。\n",
    ]
    for label, eps, folder in [("入門講座", planb, "planb"), ("β版", beta, "beta")]:
        eps = [e for e in eps.values() if e.problem]
        if not eps:
            continue
        out.append(f"## {label}\n")
        for ep in eps:
            out.append(f"### {md_escape(ep.title)}\n")
            out.append(lines_block(ep.problem) + "\n")
            if ep.point:
                out.append('??? tip "ポイント・答え"')
                out.extend(f"    {md_escape(l)}  " for l in ep.point)
                out.append("")
            pdf = pdf_link(ep.id, "exercises")
            pdf_md = f"　｜　[PDF版]({pdf})" if pdf else ""
            out.append(f"[この回のページへ](../{folder}/{ep.id}.md){pdf_md}\n")
    write(DOCS / "exercises" / "review.md", "\n".join(out))


def build_prints(beta: dict[str, Episode], planb: dict[str, Episode]) -> None:
    out = [
        AUTO_NOTE,
        "# 復習プリント（PDF）\n",
        "各回の復習問題を、印刷して書き込める PDF にしました。"
        "1ページ目が問題と解答スペース、最後のページが解答・ポイントです。\n",
    ]
    for label, eps, folder in [("入門講座", planb, "planb"), ("β版", beta, "beta")]:
        rows = [(e, pdf_link(e.id, "exercises")) for e in eps.values()]
        rows = [(e, l) for e, l in rows if l]
        if not rows:
            continue
        out.append(f"## {label}\n")
        out.append("| 回 | タイトル | PDF |\n| :---: | :--- | :---: |")
        for e, l in rows:
            title = md_escape(re.sub(r"^【[^】]+】", "", e.title).strip())
            out.append(f"| {e.id} | [{title}](../{folder}/{e.id}.md) | [:material-file-pdf-box: PDF]({l}) |")
        out.append("")
    write(DOCS / "exercises" / "prints.md", "\n".join(out))


def main() -> None:
    beta, planb = collect()
    videos = load_videos()
    copy_assets([*beta.values(), *planb.values()])
    build_beta(beta, videos)
    build_planb(planb, videos)
    build_review(beta, planb)
    build_prints(beta, planb)
    print(f"β版 {len(beta)} 回、案B {len(planb)} 回、YouTube URL {len(videos)} 件を反映しました。")


if __name__ == "__main__":
    main()
