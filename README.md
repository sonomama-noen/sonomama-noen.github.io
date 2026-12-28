# そのまま農園・河内アカデミー イベント案内サイト

https://sonomama-noen.github.io/

イベントごとに「イベントシート」（`events/<slug>.yml`）を1枚書くと、そこから次のものが自動でできる。

| できるもの | 場所 |
|---|---|
| 詳細ページ | `/<slug>/` |
| QR用の転送URL | `/q/<qr>/`（チラシのQRには必ずこちらを入れる） |
| チラシ用QR画像 | `/<slug>/img/qr.png` |
| シェア画像（LINE・Facebook用 1200×630） | `/<slug>/img/ogp.jpg` |
| イベント一覧 | `/events/`（トップ `/` の「いま行けるイベント」にも出る） |
| いま受付中のイベントへの転送（公式LINE用） | `/q/now/`（開始日の翌日に次のイベントへ自動で切り替わる。イベントシートの `start:` が必要） |

## 流れ

```
チラシのQR → /q/<qr>/（転送） → /<slug>/（詳細ページ） → Square（決済）
```

QRには転送URLを入れるので、印刷後でも飛び先を変えられる。イベントシートに `redirect: /別のページ/` を書けば転送先が変わる（開催後のレポートなど）。

## 新しいイベントを作る

1. `events/_template.yml` をコピーして `events/<slug>.yml` にし、中身を書き換える
2. 画像を `/<slug>/img/` に置く
3. `python3 tools/build.py <slug> --ogp`
4. コミットしてプッシュすると、1〜2分で公開される

## 公式LINEの配信文

```
python3 tools/line_messages.py <slug>          # 告知・締切前・前日・お礼の4本を表示
python3 tools/line_messages.py <slug> deadline # 1本だけ
```

文面はイベントシートの `line:` で調整する。送信はしない（送るときは文面と送信先を確認してから）。

## ファイル

- `events/` … イベントシート
- `templates/lp.html.j2` … 詳細ページのテンプレート
- `site.yml` … トップと英語ページに出す人物紹介・これまでの催し
- `templates/home.html.j2`, `events.html.j2`, `en.html.j2` … トップ・イベント一覧・英語ページのテンプレート（`_site_*.j2` と `_event_cards.html.j2` は共通部品）
- `assets/site.css`, `assets/site.js` … 上の3ページのデザインと、終わったイベントを隠す動き
- `assets/lp.css`, `assets/lp.js` … 詳細ページ共通のデザインと動き（締切カウント・申込ボタン）
- `tools/build.py` … 生成スクリプト

## ルール

- お問い合わせ先・料金・日時はイベントシートだけを直す（生成されたHTMLを直接直さない）
- Squareのトークンなど秘密の情報はこのリポジトリに置かない（公開リポジトリ）
