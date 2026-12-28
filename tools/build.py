#!/usr/bin/env python3
"""イベントシート（events/*.yml）から、サイト一式を作る。

作るもの（イベントごと）:
  /<slug>/index.html        詳細ページ
  /<slug>/img/ogp.jpg       シェア画像（1200×630。--ogp か、無いときだけ作る）
  /<slug>/img/qr.png        チラシ用のQR（転送URL入り）
  /q/<qr>/index.html        QR用の転送URL（飛び先は redirect: で変えられる）
共通:
  /index.html               トップ（農園・アカデミーの紹介。内容は site.yml と templates/home.html.j2）
  /events/index.html        イベント一覧
  /en/index.html            英語ページ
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
    if e.get("schedule"): nav.append(("schedule", e["schedule"].get("nav", "タイムスケジュール")))
    if e.get("cast"): nav.append(("cast", e["cast"].get("nav", "出演者")))
    for x in e.get("extra_sections") or []:
        nav.append((x["id"], x.get("nav", x["label"])))
    if e.get("access"): nav.append(("access", e["access"].get("nav", "会場・駐車場")))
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
    th = e.get("theme") or {}
    hexrgb = lambda h: tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    paper = hexrgb(th["bg"]) if th.get("bg") else paper
    ink = hexrgb(th["ink"]) if th.get("ink") else ink
    red = hexrgb(th["red"]) if th.get("red") else red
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
        sub = str(e["title_sub"]).strip()
        sf = fit(sub, serif, 64)
        d.text((x0, y), sub, font=sf, fill=ink)
        y += sf.size + 30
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
var now = Date.now(), to = "/events/";
for (var i = 0; i < ev.length; i++) {{ if (now < Date.parse(ev[i].until)) {{ to = ev[i].url; break; }} }}
location.replace(to + location.search);
</script>
</head>
<body><p><a href="/events/">受付中のイベントはこちら</a></p></body>
</html>
""", encoding="utf-8")


# ---- 一陽来復まつり用のシェア画像（ogp.style: ichiyo）----
# デザインシステム「一陽来復まつり2026」の書体（Google Fonts・OFL）を使う。
# フォントはリポジトリに入れず、初回だけGitHubのgoogle/fontsから ~/.cache/sonomama-fonts に取ってくる。
FONT_CACHE = pathlib.Path.home() / ".cache" / "sonomama-fonts"
FONT_SRC = {
    "mincho": "ofl/shipporiminchob1/ShipporiMinchoB1-ExtraBold.ttf",
    "gothic": "ofl/zenkakugothicnew/ZenKakuGothicNew-Bold.ttf",
    "latin": "ofl/cormorantgaramond/CormorantGaramond-Italic%5Bwght%5D.ttf",
}


def font_path(key):
    import urllib.request
    FONT_CACHE.mkdir(parents=True, exist_ok=True)
    p = FONT_CACHE / (key + ".ttf")
    if not p.exists():
        urllib.request.urlretrieve("https://raw.githubusercontent.com/google/fonts/main/" + FONT_SRC[key], p)
    return p


def build_ogp_ichiyo(e):
    from PIL import Image, ImageDraw, ImageFont
    img_dir = ROOT / e["slug"] / "img"
    o = e.get("ogp") or {}
    fv = e.get("fv") or {}
    W, H = 1200, 630
    paper, light, ink, shu = (0xEE, 0xD1, 0xB2), (0xF8, 0xEB, 0xD5), (0x3B, 0x2F, 0x63), (0xC8, 0x45, 0x2F)
    im = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(im)

    def f(key, size):
        ft = ImageFont.truetype(str(font_path(key)), size)
        if key == "latin":
            ft.set_variation_by_name("SemiBold Italic")
        return ft

    # 左：挿絵（太陽を上に）。外枠の内側に収める
    m, pw = 21, 520
    hero = Image.open(img_dir / e["images"]["hero"]).convert("RGB")
    sw = 560
    sh = round(hero.height * sw / hero.width)
    hero = hero.resize((sw, sh), Image.LANCZOS).crop((20, 0, 20 + pw, H - 2 * m))
    im.paste(hero, (m, m))
    # 太陽の中に縦書きの題字（2字×2列、右の列から）
    daiji = fv.get("daiji") or ""
    if len(daiji) == 4:
        cx, cy, fs = m + sw * 0.5 - 20, m + sh * 0.125, 54
        ft = f("mincho", fs)
        for col, chars in enumerate((daiji[:2], daiji[2:])):
            x = cx + fs / 2 - col * fs
            for row, ch in enumerate(chars):
                d.text((x, cy - fs / 2 + row * fs), ch, font=ft, fill=light, anchor="mm")
    d.line([(m + pw, m), (m + pw, H - m)], fill=ink, width=3)

    # 右：文字
    x0, right = m + pw + 48, W - 52
    avail = right - x0

    def fit(text, key, size):
        while size > 18 and d.textlength(text, font=f(key, size)) > avail:
            size -= 2
        return f(key, size)

    d.text((x0, 58), e["kicker"], font=fit(e["kicker"], "gothic", 26), fill=ink)
    if e.get("title_sub"):
        d.text((x0, 100), str(e["title_sub"]), font=f("latin", 46), fill=ink)
    tf = fit(e["title"], "mincho", 84)
    d.text((x0, 150), e["title"], font=tf, fill=ink)
    y = 150 + tf.size + 42
    d.line([(x0, y), (right, y)], fill=ink, width=3)
    y += 22
    date = fv.get("date") or o.get("date") or ""
    df = fit(date, "mincho", 60)
    d.text((x0, y), date, font=df, fill=shu)
    y += df.size + 18
    for k in ("time", "place"):
        if o.get(k):
            d.text((x0, y), o[k], font=fit(o[k], "gothic", 25), fill=ink)
            y += 40
    # 締切バッジ：朱の地・角を立てる・藍のずらし影・少し傾ける
    if o.get("badge"):
        bf = f("gothic", 28)
        tw = d.textlength(o["badge"], font=bf)
        bw, bh, sd = int(tw + 44), 60, 5
        badge = Image.new("RGBA", (bw + sd + 20, bh + sd + 20), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        bd.rectangle([10 + sd, 10 + sd, 10 + sd + bw, 10 + sd + bh], fill=ink)
        bd.rectangle([10, 10, 10 + bw, 10 + bh], fill=shu)
        bd.text((10 + bw / 2, 10 + bh / 2), o["badge"], font=bf, fill=light, anchor="mm")
        badge = badge.rotate(1.5, resample=Image.BICUBIC, expand=True)
        im.paste(badge, (x0 - 10, y + 22), badge)
    # 外枠
    d.rectangle([m - 3, m - 3, W - m + 2, H - m + 2], outline=ink, width=3)
    im.save(img_dir / "ogp.jpg", quality=90)


def build_site(events):
    """トップ（/）、イベント一覧（/events/）、英語ページ（/en/）を作る。内容は site.yml とイベントシート。"""
    conf = yaml.safe_load((ROOT / "site.yml").read_text(encoding="utf-8"))
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=False)

    def sort_key(e):
        # 締切のないイベントは開始日で並べる
        start = e.get("start")
        return deadline_iso(e) or (start.isoformat() if isinstance(start, dt.datetime) else "")
    opened = []
    for e in sorted(events, key=sort_key):
        if e.get("status") in ("closed", "hidden"):
            continue
        start = e.get("start")
        # 開始の翌日になったら、ブラウザ側で一覧から隠す
        opened.append({**e, "_until": (start + dt.timedelta(days=1)).isoformat()
                       if isinstance(start, dt.datetime) else None})
    common = {**conf, "events_open": opened, "line_url": LINE_URL, "site": SITE,
              "mikan_open": any(e["slug"].startswith("mikangari") for e in opened)}
    pages = [
        ("/", "home.html.j2", "ja", "そのまま農園｜河内アカデミー（熊本市西区河内町）",
         "耕さず、草も取らず、肥料も農薬も使わない。熊本市河内町のみかんの実験農園「そのまま農園」と、学びの場「河内アカデミー」のサイトです。"),
        ("/events/", "events.html.j2", "ja", "イベント｜そのまま農園・河内アカデミー",
         "そのまま農園・河内アカデミー（熊本市西区河内町）で受付中のイベントと、これまでの催し。"),
        ("/en/", "en.html.j2", "en", "Sonomama Farm | Kawachi Academy, Kumamoto, Japan",
         "An experimental mikan orchard in Kumamoto, Japan. No tilling, no weeding, no fertilizer, no pesticides."),
    ]
    for path, tpl, lang, title, desc in pages:
        out = ROOT / path.strip("/")
        out.mkdir(exist_ok=True)
        (out / "index.html").write_text(
            env.get_template(tpl).render(**common, path=path, lang=lang, title=title, desc=desc), encoding="utf-8")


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
            (build_ogp_ichiyo if (e.get("ogp") or {}).get("style") == "ichiyo" else build_ogp)(e)
        print(f"{e['slug']}: {url}  QR→ {q}")
    build_site(events)
    build_now(events)


if __name__ == "__main__":
    sys.exit(main())
