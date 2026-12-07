# チャンネル公式サイト（`website/`）

YouTube チャンネル「大学数学のメガネ」の紹介サイト。**MkDocs Material** を使い、ページはすべて Markdown（`.md`）で書く。数式は LaTeX と同じ `$...$` / `$$...$$` で書ける。

以下のコマンドはすべて `projects/youtube-math/website/` フォルダで実行する。

## 1. 手元で見る（プレビュー）

```bash
.venv/bin/mkdocs serve
```

ブラウザで http://127.0.0.1:8000/ を開く。ファイルを保存すると自動で再読み込みされる。終了は `Ctrl + C`。

## 2. フォルダ構成

```text
website/
├── mkdocs.yml              # サイト設定（サイト名・メニュー・色）
├── videos.yml              # 公開した YouTube URL（書くと動画が埋め込まれる）
├── requirements.txt        # 必要なパッケージ（mkdocs は 2.0 系と互換がないため 1.x に固定）
├── scripts/sync_site.py    # メタデータ → ページの自動生成
├── templates/exercise_template.md  # 演習プリントのひな形
└── docs/                   # ★ サイトの中身
    ├── index.md            # トップページ（手書き）
    ├── about.md            # チャンネルについて（手書き）
    ├── planb/index.md      # 入門講座の案内（手書き）
    ├── planb/roadmap.md    # 講義リスト（自動生成）
    ├── planb/episodes.md, planb/bNN.md   # 公開済みの回（自動生成）
    ├── beta/               # β版の一覧と各回（自動生成）
    └── exercises/
        ├── index.md        # 演習問題トップ（手書き）
        ├── review.md       # 復習問題まとめ（自動生成）
        ├── ex01_equivalence.md  # 演習プリント（手書き）
        └── pdf/            # 配布用 PDF を置く場所
```

「自動生成」のページは直接編集しない（次回の実行で上書きされる）。元データ（各回の `output/*_metadata.md`、`docs/planB_lecture_list.md`）を直してから、次を実行する：

```bash
.venv/bin/python scripts/sync_site.py
```

**新しい回を作ったとき・YouTube に公開したとき**も、このコマンドを1回実行すれば一覧・講義リスト・復習問題まとめに反映される。

## 3. 演習問題を追加する

1. `templates/exercise_template.md` を `docs/exercises/ex02_テーマ.md` のようにコピーして書く。
2. `mkdocs.yml` の `nav:` → `演習プリント:` に1行追加する：
   ```yaml
          - 写像と値域: exercises/ex02_mapping.md
   ```
3. `docs/exercises/index.md` の表にも1行追加する。
4. PDF も配る場合は `docs/exercises/pdf/` に置き、ページ内でリンクする（LaTeX で作った復習プリントをそのまま置ける）。

折りたたみの書き方：

```markdown
??? success "答え"
    行頭に半角スペース4つ。この中に解答を書く。
```

`??? note`（ヒント・青）、`??? success`（答え・緑）、`??? tip`（ポイント）、`!!! warning`（注意・最初から開いている）などが使える。

## 4. 公開する（インターネットに出す）

**GitHub Pages**（無料）で公開する。`website/` 自体が Git リポジトリになっていて、GitHub に push すると `.github/workflows/deploy.yml` が自動でビルド・公開する（`https://<ユーザー名>.github.io/<リポジトリ名>/`）。

更新するときの流れ：

```bash
.venv/bin/python scripts/sync_site.py      # 新しい回・URL を反映
zsh scripts/build_prints.sh                # 復習プリント PDF を作り直す（tex を足したとき）
git add -A && git commit -m "更新内容のメモ" && git push
```

push から1〜2分で公開サイトに反映される。

### 復習プリント（PDF）を追加する

`prints/<回ID>.tex`（例：`prints/b06.tex`）を既存のものをコピーして書き、`zsh scripts/build_prints.sh b06` を実行すると `docs/exercises/pdf/b06_review.pdf` ができる。続けて `sync_site.py` を実行すると、その回のページと PDF 一覧にボタンが付く。著者名は入れない（共通スタイル `prints/review.sty`）。

### 公開前チェック

- `docs/` に個人情報（本名・学部名・連絡先）や、`.env`・原著 PDF などが入っていないか。
- 配信者プロフィールは「早稲田数学科4年」程度に留める（プロジェクト規約）。

## 5. 環境を作り直すとき

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
