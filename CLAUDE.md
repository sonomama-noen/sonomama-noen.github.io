# このリポジトリでの作業ルール

- 公開リポジトリ（GitHub Pages）。秘密の情報（Squareのトークン、個人の電話番号以外の個人情報）は置かない。
- 詳細ページは `events/<slug>.yml` から `python3 tools/build.py <slug>` で生成する。生成物（`/<slug>/index.html`, `/q/*`, `/index.html`, `/events/index.html`, `/en/index.html`）を手で直さない。
- デザインの変更は `assets/lp.css` と `templates/lp.html.j2` で行い、全イベントに効く。
- 例外：イベントシートに `template:` を書いたイベントだけ別テンプレートを使う。一陽来復まつり2026は `templates/lp-ichiyo.html.j2` ＋ `assets/lp-ichiyo.css`（印刷済みチラシに合わせた木版デザイン）。
- トップ・イベント一覧・英語ページは `site.yml` と `templates/`（home / events / en）、`assets/site.css` で直す。終わったイベントはイベントシートを `status: closed` にして、`site.yml` の `past:` に1行足す。
- みかんの写真は野田ちか子さん撮影。クレジットはページの一番下だけに出し、写真の上には載せない。
- チラシに載せるQRは必ず `/q/<qr>/` の転送URLにする（印刷後に飛び先を変えられるように）。
- YAMLの流れ形式 `[a, b]` では、カンマを含む値（1,000円）と時刻（17:30）を必ず引用符で囲む。
- 返信やコミットメッセージは日本語。
