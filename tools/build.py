#!/usr/bin/env python3
"""イベントシート（events/*.yml）から、サイト一式を作る。

作るもの（イベントごと）:
  /<slug>/index.html        詳細ページ
  /<slug>/img/ogp.jpg       シェア画像（1200×630。--ogp か、無いときだけ作る）
  /<slug>/img/qr.png        チラシ用のQR（転送URL入り）
  /q/<qr>/index.html        QR用の転送URL（飛び先は redirect: で変えられる）
共通:
  /index.html               イベント一覧
  /q/now/index.html         いま受付中のイベントへの転送（公式LINE用。開始の翌日に次のイベントへ自動で切り替わる）

使い方:
  python3 tools/build.py            # 全イベント
  python3 tools/build.py ichiyo-2026 --ogp   # 1件だけ、シェア画像も作り直す
"""
import argparse, datetime as dt, html, pathlib, sys, urllib.parse

import yaml
from jinja2 import Environment, FileSystemLoader

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://sonomama-noen.github.io"
JST = dt.timezone(dt.timedelta(hours=9))
# 公式LINEの友だち追加URL（追加経路「詳細ページ」）。イベントシートに line_url: を書くと上書きできる
LINE_URL = "https://lin.ee/YoSwiT0"


def load_events():
    out = []
    for p in sorted((ROOT / "events").glob("*.yml")):
        if p.name.startswith("_"):
            continue
        e = yaml.safe_load(p.read_text(encoding="utf-8"))
        e["_file"] = p.name
        out.append(e)
    return out


def deadline_iso(e):
    d = e.get("deadline")
    if not d:
        return None
    if isinstance(d, dt.datetime):
        return d.isoformat()
    if isinstance(d, dt.date):
        return dt.datetime.combine(d, dt.time(23, 59, 59), JST).isoformat()
    return str(d)


def make_env(e):
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=False,
                      trim_blocks=False, lstrip_blocks=False)
    dl = deadline_iso(e)
    count = f'<span class="count" data-deadline="{dl}"></span>' if dl else ""
    count_light = (f'<span class="count" data-deadline="{dl}" style="background:#fff;color:var(--red);'
                   f'margin:0 6px 0 0"></span>') if dl else ""
    env.filters["fill"] = lambda s: str(s).replace("{count}", count).replace("{count_light}", count_light)
    env.filters["br"] = lambda s: "<br>".join(str(s).splitlines())
    env.filters["urlencode"] = lambda s: urllib.parse.quote(str(s))
    return env


def nav_for(e):
    nav = []
    if e.get("about"): nav.append(("about", e["about"].get("nav", e["about"]["label"])))
    if e.get("fees"): nav.append(("fee", "料金"))
    if e.get("schedule"): nav.append(("schedule", "タイムスケジュール"))
    if e.get("cast"): nav.append(("cast", "出演者"))
    for x in e.get("extra_sections") or []:
        nav.append((x["id"], x.get("nav", x["label"])))
    if e.get("access"): nav.append(("access", "会場・駐車場"))
    if e.get("faq"): nav.append(("faq", "よくある質問"))
    nav.append(("apply", "申込・お問い合わせ"))
    return nav


def image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def build_page(e):
    slug = e["slug"]
    out_dir = ROOT / slug
    out_dir.mkdir(exist_ok=True)
    url = f"{SITE}/{slug}/"
    # イベントシートに template: を書くと、そのイベントだけ別のテンプレートを使える（例：lp-ichiyo.html.j2）
    tpl = make_env(e).get_template(e.get("template") or "lp.html.j2")
    page = tpl.render(e=e, url=url, nav=nav_for(e), line_url=e.get("line_url") or LINE_URL,
                      hero_size=image_size(out_dir / "img" / e["images"]["hero"]))
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    return url


def build_redirect(e):
    if not e.get("qr"):
        return None
    target = e.get("redirect") or f"/{e['slug']}/"
    url = f"{SITE}/{e['slug']}/"
    d = ROOT / "q" / e["qr"]
    d.mkdir(parents=True, exist_ok=True)
    t = html.escape(e["share_title"])
    desc = html.escape(e["description"])
    (d / "index.html").write_text(f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>{t}</title>
<meta name="robots" content="noindex">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{url}img/ogp.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta http-equiv="refresh" content="0; url={target}">
<link rel="canonical" href="{target}">
<script>location.replace('{target}' + location.search);</script>
</head>
<body><p><a href="{target}">{t} の案内ページへ</a></p></body>
</html>
""", encoding="utf-8")
    return f"{SITE}/q/{e['qr']}/"


def build_qr(e, q_url):
    import qrcode
    img_dir = ROOT / e["slug"] / "img"
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2, box_size=20)
    qr.add_data(q_url)
    qr.make(fit=True)
    qr.make_image(fill_color="black", back_color="white").save(img_dir / "qr.png")


def build_ogp(e):
    from PIL import Image, ImageDraw, ImageFont
    img_dir = ROOT / e["slug"] / "img"
    o = e.get("ogp") or {}
    W, H = 1200, 630
    paper, ink, red = (242, 226, 203), (47, 37, 82), (192, 63, 42)
    im = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(im)
    hero = Image.open(img_dir / e["images"]["hero"]).convert("RGB")
    hw = min(int(H * hero.width / hero.height), 600)
    hero = hero.resize((int(H * hero.width / hero.height), H), Image.LANCZOS).crop((0, 0, hw, H))
    im.paste(hero, (0, 0))
    serif = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Black.ttc"
    sans = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
    f = lambda p, s: ImageFont.truetype(p, s, index=0)
    x0, right = hw + 50, W - 50
    avail = right - x0

    def fit(text, path, size):
        while size > 20 and d.textlength(text, font=f(path, size)) > avail:
            size -= 2
        return f(path, size)

    d.text((x0, 70), e["kicker"], font=fit(e["kicker"], sans, 26), fill=red)
    title_font = fit(e["title"], serif, 96)
    d.text((x0, 118), e["title"], font=title_font, fill=ink)
    y = 118 + title_font.size + 14
    if e.get("title_sub"):
        d.text((x0, y), str(e["title_sub"]), font=f(serif, 64), fill=ink)
        y += 64 + 30
    d.line([(x0, y), (right, y)], fill=ink, width=3)
    y += 22
    if o.get("date"):
        d.text((x0, y), o["date"], font=fit(o["date"], serif, 46), fill=ink); y += 64
    for k in ("time", "place"):
        if o.get(k):
            d.text((x0, y), o[k], font=fit(o[k], sans, 26), fill=ink); y += 48
    if o.get("badge"):
        bf = fit(o["badge"], sans, 24)
        bw = d.textlength(o["badge"], font=bf) + 56
        d.rounded_rectangle([x0, H - 100, x0 + bw, H - 45], radius=28, fill=red)
        d.text((x0 + bw / 2, H - 73), o["badge"], font=bf, fill="white", anchor="mm")
    im.save(img_dir / "ogp.jpg", quality=88)


def build_now(events):
    """/q/now/ … いま受付中のイベントへ転送する固定URL（公式LINEのリッチメニュー・あいさつで使う）。
    開いた時点の日時で、終わっていないイベントのうち一番早いものを選ぶ（ブラウザ側で判定するので、
    イベントが終わっても作り直し不要）。該当がなければイベント一覧へ。"""
    items = []
    for e in events:
        if e.get("status") != "open":
            continue
        start = e.get("start")
        if isinstance(start, dt.datetime):
            until = start + dt.timedelta(days=1)
        else:
            until = dt.datetime.fromisoformat(deadline_iso(e)) if deadline_iso(e) else None
        if until:
            items.append({"url": f"/{e['slug']}/", "until": until.isoformat()})
    items.sort(key=lambda x: x["until"])
    import json
    d = ROOT / "q" / "now"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>受付中のイベント｜そのまま農園・河内アカデミー</title>
<meta name="robots" content="noindex">
<script>
var ev = {json.dumps(items, ensure_ascii=False)};
var now = Date.now(), to = "/";
for (var i = 0; i < ev.length; i++) {{ if (now < Date.parse(ev[i].until)) {{ to = ev[i].url; break; }} }}
location.replace(to + location.search);
</script>
</head>
<body><p><a href="/">受付中のイベントはこちら</a></p></body>
</html>
""", encoding="utf-8")


def build_index(events):
    def sort_key(e):
        return deadline_iso(e) or ""
    cards = []
    for e in sorted(events, key=sort_key):
        if e.get("status") == "hidden":
            continue
        l = e.get("listing") or {}
        closed = ' <span style="color:#6b6257">（受付終了）</span>' if e.get("status") == "closed" else ""
        cards.append(f'<a class="card" href="/{e["slug"]}/"><div class="date">{l.get("date", "")}</div>'
                     f'<div class="name">{e["title"]}{e.get("title_sub") or ""}{closed}</div>'
                     f'<div>{l.get("summary", "")}</div></a>')
    tpl = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    page = tpl.replace("{{cards}}", "\n".join(cards)).replace("{{line_url}}", LINE_URL)
    (ROOT / "index.html").write_text(page, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--ogp", action="store_true", help="シェア画像を作り直す")
    a = ap.parse_args()
    events = load_events()
    for e in events:
        if a.slugs and e["slug"] not in a.slugs:
            continue
        url = build_page(e)
        q = build_redirect(e)
        if q:
            build_qr(e, q)
        if a.ogp or not (ROOT / e["slug"] / "img" / "ogp.jpg").exists():
            build_ogp(e)
        print(f"{e['slug']}: {url}  QR→ {q}")
    build_index(events)
    build_now(events)


if __name__ == "__main__":
    sys.exit(main())
