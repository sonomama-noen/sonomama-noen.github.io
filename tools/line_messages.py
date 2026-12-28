#!/usr/bin/env python3
"""イベントシート（events/*.yml）から、公式LINEの配信文を作る。

作る配信（4種類）:
  announce   新しいイベントのお知らせ（公開したらすぐ）
  deadline   締切前のリマインド（締切の3日前）
  daybefore  前日のリマインド（開催前日の夕方）
  thanks     お礼（開催の翌日）

使い方:
  python3 tools/line_messages.py ichiyo-2026              # 4本すべてを表示
  python3 tools/line_messages.py ichiyo-2026 deadline     # 1本だけ
  python3 tools/line_messages.py ichiyo-2026 --json       # 送信スクリプト用にJSONで出す

イベントシートの line: に書いた内容で、文面の一部を差し替えられる（events/_template.yml 参照）。
このスクリプトは文面を作るだけで、送信はしない。
"""
import argparse, datetime as dt, json, pathlib, re, sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://sonomama-noen.github.io"
JST = dt.timezone(dt.timedelta(hours=9))
WEEK = "月火水木金土日"
KINDS = ("announce", "deadline", "daybefore", "thanks")
LIMIT = 500  # LINE公式アカウントの管理画面で1吹き出しに入る文字数


def load(slug):
    p = ROOT / "events" / f"{slug}.yml"
    if not p.exists():
        sys.exit(f"イベントシートがありません: {p}")
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def to_dt(v):
    if not v:
        return None
    if isinstance(v, dt.datetime):
        return v if v.tzinfo else v.replace(tzinfo=JST)
    if isinstance(v, dt.date):
        return dt.datetime.combine(v, dt.time(23, 59, 59), JST)
    return dt.datetime.fromisoformat(str(v)).astimezone(JST)


def jdate(d, time=False):
    s = f"{d.month}月{d.day}日（{WEEK[d.weekday()]}）"
    return s + (f"{d.hour}:{d.minute:02d}" if time else "")


def clean(s):
    """イベントシートの {count} などの置き換え用の印と、HTMLタグを消す。"""
    s = re.sub(r"\{count[a-z_]*\}", "", str(s))
    return re.sub(r"<[^>]+>", "", s).strip()


def facts(e):
    return {k: clean(v) for k, v in (e.get("facts") or [])}


def first_sentence(text):
    text = clean(text)
    m = re.match(r"(.+?。)", text)
    return m.group(1) if m else text


def page_url(e):
    # LINE経由の流入を区別できるように ?from=line を付ける
    return f"{SITE}/{e['slug']}/?from=line"


def name(e):
    # line.name があればそれを使う（例：上映会「未来へつなぐ命 森と水」）
    return (e.get("line") or {}).get("name") or f"{e['title']}{e.get('title_sub') or ''}"


def build(e):
    L = e.get("line") or {}
    f = facts(e)
    deadline = to_dt(e.get("deadline"))
    start = to_dt(e.get("start"))
    url = page_url(e)
    hook = L.get("hook") or e.get("kicker", "")
    price = f.get("参加費") or f.get("料金") or ""
    place = f.get("会場") or ""
    when = f.get("日時") or (e.get("listing") or {}).get("date", "")
    dl_label = L.get("deadline_label") or "お申し込みの締切"
    deadline_line = f"{dl_label}は{jdate(deadline)}です。" if deadline else ""
    out = {}

    # 1. 告知：何が得られるか（ベネフィット）→ 具体（日時・場所・料金）→ 締切 → 行動
    # 中身の見どころ：line.points がなければタイムスケジュールの項目名から作る
    points = L.get("points") or []
    if not points:
        for d in (e.get("schedule") or {}).get("days") or []:
            for item in d.get("items") or []:
                if item[1] not in points and "受付" not in item[1]:
                    points.append(item[1])
        points = points[:5]
    out["announce"] = "\n".join(x for x in [
        "【新しいイベントのお知らせ】",
        f"{name(e)}",
        f"― {hook}",
        "",
        f"▼{L.get('points_label') or '見どころ'}" if points else "",
        *[f"・{p}" for p in points],
        "",
        f"📅 {when}" if when else "",
        f"📍 {place}" if place else "",
        f"💴 {price}" if price else "",
        "",
        deadline_line,
        L.get("announce_note", ""),
        "",
        "▼くわしく・お申し込み",
        url,
    ] if x is not None).strip()

    # 2. 締切前：残り日数（緊急性）→ 逃すと何を失うか → 行動
    if deadline:
        out["deadline"] = "\n".join([
            f"【締切まであと3日】{name(e)}",
            "",
            f"{jdate(deadline)}が{dl_label}です。",
            L.get("deadline_note") or "準備の都合で、締切後のお申し込みはお受けできません。",
            "",
            f"📅 {when}" if when else "",
            f"💴 {price}" if price else "",
            "",
            "迷っている方は、いまのうちにどうぞ。",
            "▼お申し込みはこちら",
            url,
        ]).strip()

    # 3. 前日：当日迷わないための情報だけ（時間・場所・持ち物・駐車場）
    access = e.get("access") or {}
    # 駐車場：いちばん大事な1行目と、「!」の付いた注意だけ
    p_items = (access.get("parking") or {}).get("items") or []
    parking = [clean(i).lstrip("!") for n, i in enumerate(p_items) if n == 0 or str(i).startswith("!")]
    bring = L.get("bring") or []
    lines = [
        f"【明日です】{name(e)}",
        "",
        "お申し込みいただいた皆さま、明日お会いできるのを楽しみにしています。",
        "",
        f"📅 {when}" if when else "",
        f"📍 {access.get('address') or place}",
    ]
    if bring:
        lines += ["", "▼持ち物"] + [f"・{b}" for b in bring]
    if parking:
        lines += ["", "▼駐車場"] + [f"・{p}" for p in parking]
    if L.get("daybefore_note"):
        lines += ["", L["daybefore_note"]]
    lines += [
        "",
        "当日の受付でお名前をお伝えください。",
        f"▼地図・当日の流れ\n{url}",
        "",
        L.get("walk_in_note", ""),
    ]
    out["daybefore"] = "\n".join(lines).strip()

    # 4. お礼：感謝 → 次につながる案内（一覧ページ）
    out["thanks"] = "\n".join([
        f"【ありがとうございました】{name(e)}",
        "",
        L.get("thanks_body") or "ご参加いただいた皆さま、本当にありがとうございました。"
        "当日の様子は、あらためてレポートでお届けします。",
        "",
        "次のイベントも準備中です。決まりしだい、このLINEで先にお知らせします。",
        "▼これからのイベント",
        f"{SITE}/events/?from=line",
    ]).strip()

    # 送る日時の目安（自動送信で使う）
    when_send = {"announce": None, "thanks": None, "deadline": None, "daybefore": None}
    if deadline:
        when_send["deadline"] = (deadline - dt.timedelta(days=3)).replace(hour=19, minute=0, second=0)
    if start:
        when_send["daybefore"] = (start - dt.timedelta(days=1)).replace(hour=18, minute=0, second=0)
        when_send["thanks"] = (start + dt.timedelta(days=1)).replace(hour=19, minute=0, second=0)
    return out, when_send


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("kind", nargs="?", choices=KINDS)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    e = load(a.slug)
    msgs, when = build(e)
    kinds = [a.kind] if a.kind else [k for k in KINDS if k in msgs]
    if a.json:
        print(json.dumps([{"kind": k, "send_at": when[k].isoformat() if when.get(k) else None,
                           "text": msgs[k]} for k in kinds], ensure_ascii=False, indent=2))
        return
    labels = {"announce": "告知", "deadline": "締切前", "daybefore": "前日", "thanks": "お礼"}
    for k in kinds:
        t = msgs[k]
        at = f"（送る目安：{jdate(when[k], time=True)}）" if when.get(k) else "（送る目安：公開後すぐ）" if k == "announce" else ""
        warn = f"  ※{len(t)}文字。{LIMIT}文字を超えています" if len(t) > LIMIT else f"  {len(t)}文字"
        print(f"===== {labels[k]} {at}{warn}\n{t}\n")


if __name__ == "__main__":
    sys.exit(main())
